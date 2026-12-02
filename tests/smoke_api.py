"""使用 Python 标准库测试已启动的本机 Flask 服务。仅对一次性演示数据库运行。"""

import argparse
from http.cookiejar import CookieJar
from ipaddress import ip_address
import json
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener


DEMO_PASSWORD = 'Mellow123!'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


class Api:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def request(self, method, path, *, payload=None, status=200, code=None):
        headers = {'Accept': 'application/json'}
        data = None
        if payload is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        request = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=10) as response:
                actual, content = response.status, response.read()
        except HTTPError as response:
            with response:
                actual, content = response.code, response.read()
        except (URLError, TimeoutError) as error:
            raise RuntimeError(f'{method} {path} 连接失败，请检查 Flask 服务：{error}') from error

        detail = f'{method} {path} 返回 HTTP {actual}'
        require(actual == status, f'{detail}，预期 {status}。响应：{content.decode("utf-8", errors="replace")[:300]}')
        try:
            result = json.loads(content)
        except (ValueError, UnicodeError) as error:
            raise RuntimeError(f'{detail}，响应不是有效的 JSON。') from error
        require(isinstance(result, dict), f'{detail}，响应应为 JSON 对象。')
        if code is not None:
            require(result.get('code') == code, f'{detail}，预期错误码 {code}，实际 {result.get("code")}。')
        return result


def login(base_url, role):
    api = Api(base_url)
    user = api.request('POST', '/api/login', payload={'username': role, 'password': DEMO_PASSWORD})['user']
    require(user['role'] == role, f'{role} 演示账号的角色不正确。')
    require(api.request('GET', '/api/session')['user']['id'] == user['id'], f'{role} 登录会话未保留。')
    return api


def smoke(base_url, exhausted_id):
    public = Api(base_url)
    require(public.request('GET', '/api/health').get('ok') is True, '健康检查失败。')
    menu = public.request('GET', '/api/menu')
    require(menu['categories'] and menu['products'], '菜单为空，请先导入样例数据。')
    products = {product['id']: product for product in menu['products']}
    exhausted = products.get(exhausted_id)
    require(exhausted and not exhausted['available'],
            f'菜单商品 {exhausted_id} 未缺货，请使用初始样例库或通过参数指定另一个缺货商品。')
    target = next((product for product in products.values() if product['available']), None)
    require(target is not None, '样例菜单中没有可点商品。')

    public.request('GET', '/api/orders', status=401)
    customer = login(base_url, 'customer')
    kitchen = login(base_url, 'kitchen')
    admin = login(base_url, 'admin')
    customer.request('GET', '/api/admin/dashboard', status=403, code='forbidden')

    before = customer.request('GET', '/api/orders')['orders']
    customer.request('POST', '/api/orders', payload={'items': [{'product_id': exhausted_id, 'quantity': 1}]},
                     status=409, code='insufficient_stock')
    after = customer.request('GET', '/api/orders')['orders']
    require({row['id'] for row in before} == {row['id'] for row in after}, '缺货请求新增了订单。')

    order = customer.request('POST', '/api/orders',
                             payload={'items': [{'product_id': target['id'], 'quantity': 1}]}, status=201)['order']
    require(order['status'] == 'pending', '新订单没有进入待接单状态。')
    updated = next(product for product in public.request('GET', '/api/menu')['products'] if product['id'] == target['id'])
    require(updated['available_stock'] == target['available_stock'] - 1, '下单后可售库存未减少一杯。')

    review_path = f'/api/orders/{order["id"]}/review'
    status_path = f'/api/orders/{order["id"]}/status'
    feedback = {'rating': 5, 'comment': '自动冒烟测试订单'}
    customer.request('POST', review_path, payload=feedback, status=409, code='review_requires_completed_order')
    kitchen.request('PATCH', status_path, payload={'status': 'ready'}, status=409, code='invalid_order_transition')
    for phase in ('preparing', 'ready', 'completed'):
        updated_order = kitchen.request('PATCH', status_path, payload={'status': phase})['order']
        require(updated_order['status'] == phase, f'订单未进入 {phase} 状态。')

    review = customer.request('POST', review_path, payload=feedback, status=201)['review']
    require(review['rating'] == feedback['rating'], '订单评价未保存。')
    customer.request('POST', review_path, payload=feedback, status=409, code='review_exists')
    history = customer.request('GET', '/api/orders')['orders']
    require(any(row['id'] == order['id'] and row['status'] == 'completed' for row in history), '历史订单未更新。')

    dashboard = admin.request('GET', '/api/admin/dashboard')
    require(len(dashboard['trend']) == 7 and dashboard['staff'], '七日趋势或员工统计缺失。')
    print(f'通过。健康、登录权限、菜单、缺货回滚、扣库存、出餐、评价及统计均已验证。测试订单号：{order["id"]}')


def loopback_url(value):
    try:
        url = urlsplit(value)
        host = url.hostname or ''
        loopback = host == 'localhost' or ip_address(host).is_loopback
    except ValueError:
        loopback = False
    if not loopback or url.scheme not in ('http', 'https') or url.username or url.query or url.fragment:
        raise argparse.ArgumentTypeError('请输入本机 Flask 地址，例如 http://127.0.0.1:5000。')
    return value


def main():
    parser = argparse.ArgumentParser(description='测试已启动的 Flask API。仅用于已导入 seed.sql 的一次性演示库。')
    parser.add_argument('--base-url', type=loopback_url, default='http://127.0.0.1:5000', help='本机 Flask 地址')
    parser.add_argument('--out-of-stock-product-id', type=int, default=8, help='缺货商品编号，默认使用抹茶拿铁 8')
    args = parser.parse_args()
    print('仅用于一次性演示库。测试会创建一笔订单及评价，并扣减库存。', flush=True)
    try:
        smoke(args.base_url, args.out_of_stock_product_id)
    except (RuntimeError, KeyError, TypeError, StopIteration) as error:
        print(f'测试失败：{error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
