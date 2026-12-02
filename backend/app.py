import json
import os
import secrets
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from flask import Flask, g, jsonify, request, send_from_directory, session
from flask.json.provider import DefaultJSONProvider
from pymysql.cursors import DictCursor
from werkzeug.security import check_password_hash


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
DIST = ROOT / 'frontend' / 'dist'
NEXT_STATUS = {'pending': 'preparing', 'preparing': 'ready', 'ready': 'completed'}
STATUS_TIMES = {'preparing': 'started_at', 'ready': 'prepared_at', 'completed': 'completed_at'}
STATUS = {*NEXT_STATUS, 'completed'}


class JSONProvider(DefaultJSONProvider):
    @staticmethod
    def default(value):
        if isinstance(value, Decimal):
            return float(value)
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        return DefaultJSONProvider.default(value)


class ApiError(Exception):
    def __init__(self, message, status=400, code='invalid_request'):
        self.message = message
        self.status = status
        self.code = code


app = Flask(__name__, static_folder=None)
app.json = JSONProvider(app)
app.config.update(
    SECRET_KEY=os.environ.get('FLASK_SECRET_KEY') or secrets.token_hex(32),
    SESSION_COOKIE_NAME='mellow_coffee_session',
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('COOKIE_SECURE') == '1',
    MAX_CONTENT_LENGTH=128 * 1024,
)


@app.errorhandler(ApiError)
def handle_api_error(error):
    return jsonify(error=error.message, code=error.code), error.status


@app.errorhandler(pymysql.MySQLError)
def handle_database_error(error):
    number = error.args[0] if error.args else None
    message = str(error.args[1]) if len(error.args) > 1 else ''
    if number == 1644:
        code, _, detail = message.partition(':')
        detail = detail.strip()
        signals = {
            'invalid_cart': ('订单明细无效。', 400),
            'unavailable_product': ('有商品已下架或尚未配置配方。', 409),
            'invalid_customer': ('顾客账号无效。', 403),
            'insufficient_stock': (f'库存不足{f"（{detail}）" if detail else ""}，整单未提交。', 409),
            'invalid_date_range': ('统计日期范围无效。', 400),
            'invalid_order_transition': ('当前订单状态不允许这一步操作。', 409),
            'prepared_by_locked': ('该订单已由其他员工接单。', 409),
            'review_requires_completed_order': ('订单完成后才可以评价。', 409),
        }
        if code in signals:
            description, status = signals[code]
            return handle_api_error(ApiError(description, status, code))
    if number in {1062, 1451, 1452}:
        return handle_api_error(ApiError('该记录重复，或关联记录不存在。', 409, 'data_conflict'))
    if number in {1264, 1366, 1406, 3819}:
        return handle_api_error(ApiError('输入值超出允许范围。'))
    if number in {1205, 1213}:
        return handle_api_error(ApiError('数据正在更新，请重试。', 409, 'retry_transaction'))
    if number in {1044, 1045, 1049, 2003, 2006, 2013}:
        app.logger.error('MySQL connection failure (%s)', number)
        return handle_api_error(ApiError('暂时无法连接数据库。', 503, 'database_unavailable'))
    app.logger.exception('Database request failed', exc_info=error)
    return handle_api_error(ApiError('数据库请求失败。', 500, 'database_error'))


def db():
    if 'db' not in g:
        g.db = pymysql.connect(
            host=os.environ.get('DB_HOST', '127.0.0.1'),
            port=int(os.environ.get('DB_PORT', '3306')),
            user=os.environ.get('DB_USER', 'mellow_app'),
            password=os.environ.get('DB_PASSWORD', ''),
            database=os.environ.get('DB_NAME', 'mellow_coffee'),
            charset='utf8mb4', cursorclass=DictCursor, autocommit=True,
            connect_timeout=4, read_timeout=10, write_timeout=10,
        )
    return g.db


@app.teardown_appcontext
def close_db(_error):
    connection = g.pop('db', None)
    if connection is not None:
        connection.close()


@contextmanager
def transaction():
    connection = db()
    connection.begin()
    try:
        yield
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def rows(query, values=()):
    with db().cursor() as cursor:
        cursor.execute(query, values)
        return cursor.fetchall()


def row(query, values=()):
    with db().cursor() as cursor:
        cursor.execute(query, values)
        return cursor.fetchone()


def write(query, values=()):
    with db().cursor() as cursor:
        cursor.execute(query, values)
        return cursor.lastrowid


def body():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError('请发送有效的 JSON 数据。')
    return payload


def text(value, label, length, *, optional=False):
    if not isinstance(value, str):
        raise ApiError(f'{label}应为文字。')
    result = value.strip()
    if len(result) > length or (not optional and not result):
        raise ApiError(f'{label}的长度无效，最多 {length} 个字符。')
    return result


def integer(value, label, low=1, high=2**63 - 1):
    if type(value) is not int or not low <= value <= high:
        raise ApiError(f'{label}超出允许范围。')
    return value


def amount(value, label, precision, maximum, *, positive=False):
    if type(value) not in (int, float, str, Decimal):
        raise ApiError(f'{label}应为数字。')
    try:
        number = Decimal(str(value))
        minimum = Decimal(10) ** -precision if positive else Decimal(0)
        if (not number.is_finite() or not minimum <= number <= maximum
                or number != number.quantize(Decimal(10) ** -precision)):
            raise InvalidOperation
    except InvalidOperation:
        raise ApiError(f'{label}超出允许范围，最多 {precision} 位小数。') from None
    return number


def flag(value):
    if type(value) is not bool:
        raise ApiError('启用状态必须为 true 或 false。')
    return value


USER_SQL = '''
    SELECT u.id, u.username, u.password_hash, u.role, u.active,
           COALESCE(c.name, e.name, u.username) AS name,
           COALESCE(c.phone, e.phone, '') AS phone,
           c.id AS customer_id, e.id AS employee_id
    FROM users u
    LEFT JOIN customers c ON c.user_id = u.id
    LEFT JOIN employees e ON e.user_id = u.id
'''


def current_user():
    if 'user' not in g:
        user_id = session.get('user_id')
        g.user = row(USER_SQL + ' WHERE u.id = %s AND u.active = 1', (user_id,)) if user_id else None
        if user_id and g.user is None:
            session.clear()
    return g.user


def user_dict(user, profile=False):
    if user is None:
        return None
    fields = ('id', 'username', 'role', 'name', 'phone') if profile else ('id', 'username', 'role', 'name')
    return {key: user[key] for key in fields}


def guard(*roles):
    def decorate(function):
        @wraps(function)
        def protected(*args, **kwargs):
            user = current_user()
            if user is None:
                raise ApiError('请先登录。', 401, 'login_required')
            if roles and user['role'] not in roles:
                raise ApiError('当前账号没有这项操作权限。', 403, 'forbidden')
            return function(*args, **kwargs)
        return protected
    return decorate


@app.get('/api/health')
def health():
    row('SELECT 1 AS ready')
    return jsonify(ok=True, status='ok')


@app.post('/api/login')
def login():
    payload = body()
    username = text(payload.get('username'), '用户名', 50)
    password = payload.get('password')
    if not isinstance(password, str) or not 0 < len(password) <= 128:
        raise ApiError('用户名或密码错误。', 401, 'invalid_credentials')
    user = row(USER_SQL + ' WHERE u.username = %s AND u.active = 1', (username,))
    if user is None or not check_password_hash(user['password_hash'], password):
        raise ApiError('用户名或密码错误。', 401, 'invalid_credentials')
    session.clear()
    session['user_id'] = user['id']
    return jsonify(user=user_dict(user))


@app.post('/api/logout')
def logout():
    session.clear()
    return jsonify(user=None)


@app.get('/api/session')
def session_info():
    return jsonify(user=user_dict(current_user()))


@app.route('/api/profile', methods=['GET', 'PATCH'])
@guard()
def profile():
    user = g.user
    if request.method == 'PATCH':
        payload = body()
        name = text(payload.get('name', user['name']), '姓名', 80)
        phone = text(payload.get('phone', user['phone']), '联系电话', 24, optional=True)
        if user['customer_id'] is not None:
            write('UPDATE customers SET name = %s, phone = %s WHERE id = %s',
                  (name, phone, user['customer_id']))
        elif user['employee_id'] is not None:
            write('UPDATE employees SET name = %s, phone = %s WHERE id = %s',
                  (name, phone, user['employee_id']))
        else:
            raise ApiError('该账户没有可编辑的联系人资料。', 409, 'profile_unavailable')
        user = row(USER_SQL + ' WHERE u.id = %s', (user['id'],))
    return jsonify(profile=user_dict(user, profile=True))


PRODUCT_SQL = '''
    SELECT p.id, p.category_id, p.name, COALESCE(p.description, '') AS description,
           p.price, COALESCE(p.image_path, '') AS image_path, p.active, c.name AS category,
           COALESCE((SELECT MIN(FLOOR(i.stock / r.quantity)) FROM recipes r
                     JOIN ingredients i ON i.id = r.ingredient_id WHERE r.product_id = p.id), 0) AS available_stock
    FROM products p JOIN categories c ON c.id = p.category_id
'''


def products(*, admin=False, product_id=None):
    if product_id is not None:
        result = rows(PRODUCT_SQL + ' WHERE p.id = %s', (product_id,))
    else:
        where = '' if admin else ' WHERE p.active = 1'
        result = rows(PRODUCT_SQL + where + ' ORDER BY p.category_id, p.id')
    for product in result:
        product['active'] = bool(product['active'])
        product['available'] = product['active'] and product['available_stock'] > 0
        if admin:
            product['recipe'] = []
    if admin and result:
        by_id = {product['id']: product for product in result}
        keys = ', '.join(['%s'] * len(by_id))
        for recipe in rows(f'SELECT product_id, ingredient_id, quantity FROM recipes WHERE product_id IN ({keys}) ORDER BY ingredient_id',
                           tuple(by_id)):
            by_id[recipe.pop('product_id')]['recipe'].append(recipe)
    return result


def categories():
    return rows('SELECT id, name FROM categories ORDER BY id')


@app.get('/api/menu')
def menu():
    return jsonify(products=products(), categories=categories())


def order_rows(*, order_id=None, status=None):
    query = '''
        SELECT o.id, o.order_no, o.customer_id, c.name AS customer_name,
               o.status, o.total_amount, o.prepared_by, e.name AS employee_name,
               o.created_at, o.started_at, o.prepared_at, o.completed_at,
               rv.id AS review_id, rv.rating AS review_rating, rv.comment AS review_comment,
               rv.created_at AS review_created_at
        FROM orders o JOIN customers c ON c.id = o.customer_id
        LEFT JOIN employees e ON e.id = o.prepared_by
        LEFT JOIN reviews rv ON rv.order_id = o.id
    '''
    conditions = []
    values = []
    if g.user['role'] == 'customer':
        conditions.append('o.customer_id = %s')
        values.append(g.user['customer_id'])
    if order_id is not None:
        conditions.append('o.id = %s')
        values.append(order_id)
    if status:
        conditions.append('o.status = %s')
        values.append(status)
    if conditions:
        query += ' WHERE ' + ' AND '.join(conditions)
    result = rows(query + ' ORDER BY o.created_at DESC, o.id DESC', tuple(values))
    if not result:
        return []
    by_id = {order['id']: order for order in result}
    keys = ', '.join(['%s'] * len(by_id))
    for order in result:
        review = {field: order.pop(f'review_{field}') for field in ('id', 'rating', 'comment', 'created_at')}
        order['review'] = review if review['id'] is not None else None
        order['items'] = []
    entries = rows(f'''
        SELECT id, order_id, product_id, product_name, quantity, unit_price,
               quantity * unit_price AS subtotal
        FROM order_items WHERE order_id IN ({keys}) ORDER BY id
    ''', tuple(by_id))
    for entry in entries:
        by_id[entry.pop('order_id')]['items'].append(entry)
    return result


def one_order(order_id):
    orders = order_rows(order_id=order_id)
    if not orders:
        raise ApiError('订单不存在。', 404, 'order_not_found')
    return orders[0]


@app.get('/api/orders')
@guard()
def list_orders():
    status = request.args.get('status')
    if status and status not in STATUS:
        raise ApiError('订单状态无效。')
    return jsonify(orders=order_rows(status=status))


@app.get('/api/orders/<int:order_id>')
@guard()
def get_order(order_id):
    return jsonify(order=one_order(order_id))


@app.post('/api/orders')
@guard('customer')
def place_order():
    submitted = body().get('items')
    if not isinstance(submitted, list) or not 1 <= len(submitted) <= 50:
        raise ApiError('订单需要包含 1 至 50 种商品。', 400, 'invalid_cart')
    items = []
    product_ids = set()
    for item in submitted:
        if not isinstance(item, dict):
            raise ApiError('订单明细无效。', 400, 'invalid_cart')
        product_id = integer(item.get('product_id'), '商品编号')
        quantity = integer(item.get('quantity'), '商品数量', 1, 99)
        if product_id in product_ids:
            raise ApiError('请合并同一种商品的数量。', 400, 'invalid_cart')
        product_ids.add(product_id)
        items.append({'product_id': product_id, 'quantity': quantity})
    with db().cursor() as cursor:
        cursor.execute('CALL sp_place_order(%s, %s, @order_id)',
                       (g.user['customer_id'], json.dumps(items)))
        while cursor.nextset():
            pass
        cursor.execute('SELECT @order_id AS id')
        order_id = cursor.fetchone()['id']
    return jsonify(order=one_order(order_id)), 201


@app.patch('/api/orders/<int:order_id>/status')
@guard('kitchen')
def change_order_status(order_id):
    target = body().get('status')
    if not isinstance(target, str) or target not in STATUS_TIMES:
        raise ApiError('订单状态无效。')
    employee = g.user['employee_id']
    if employee is None:
        raise ApiError('该账号未关联员工档案。', 403, 'employee_required')
    with transaction():
        existing = row('SELECT status, prepared_by FROM orders WHERE id = %s FOR UPDATE', (order_id,))
        if existing is None:
            raise ApiError('订单不存在。', 404, 'order_not_found')
        if NEXT_STATUS.get(existing['status']) != target:
            raise ApiError('当前订单状态不允许这一步操作。', 409, 'invalid_order_transition')
        if existing['prepared_by'] not in (None, employee):
            raise ApiError('该订单已由其他员工接单。', 409, 'prepared_by_locked')
        timestamp = STATUS_TIMES[target]
        write(f'''UPDATE orders SET status = %s, {timestamp} = CURRENT_TIMESTAMP(6),
                  prepared_by = COALESCE(prepared_by, %s) WHERE id = %s''',
              (target, employee, order_id))
    return jsonify(order=one_order(order_id))


@app.post('/api/orders/<int:order_id>/review')
@guard('customer')
def review_order(order_id):
    payload = body()
    rating = integer(payload.get('rating'), '评分', 1, 5)
    comment = text(payload.get('comment', ''), '评价', 500, optional=True)
    with transaction():
        existing = row('SELECT status FROM orders WHERE id = %s AND customer_id = %s FOR UPDATE',
                       (order_id, g.user['customer_id']))
        if existing is None:
            raise ApiError('订单不存在。', 404, 'order_not_found')
        if existing['status'] != 'completed':
            raise ApiError('订单完成后才可以评价。', 409, 'review_requires_completed_order')
        if row('SELECT id FROM reviews WHERE order_id = %s', (order_id,)):
            raise ApiError('这笔订单已经评价过。', 409, 'review_exists')
        write('INSERT INTO reviews (order_id, rating, comment) VALUES (%s, %s, %s)',
              (order_id, rating, comment))
    order = one_order(order_id)
    return jsonify(order=order, review=order['review']), 201


INGREDIENT_SQL = 'SELECT id, name, unit, stock, low_threshold FROM ingredients'


def staff_counts(first, exclusive_end):
    with db().cursor() as cursor:
        cursor.execute('CALL sp_employee_order_count(%s, %s)',
                       (datetime.combine(first, time.min), datetime.combine(exclusive_end, time.min)))
        staff = cursor.fetchall()
        while cursor.nextset():
            pass
    return staff


@app.get('/api/admin/staff-stats')
@guard('admin')
def staff_stats():
    raw_start = request.args.get('start', '')
    raw_end = request.args.get('end', '')
    try:
        start, end = date.fromisoformat(raw_start), date.fromisoformat(raw_end)
        if (start.isoformat() != raw_start or end.isoformat() != raw_end
                or start.year < 1000 or start > end):
            raise ValueError
        exclusive_end = end + timedelta(days=1)
    except (ValueError, OverflowError):
        raise ApiError('请选择有效的统计日期，结束日期不能早于开始日期。', 400, 'invalid_date_range') from None
    return jsonify(staff=staff_counts(start, exclusive_end))


@app.get('/api/admin/dashboard')
@guard('admin')
def dashboard():
    today = row('SELECT CURRENT_DATE AS today')['today']
    first = today - timedelta(days=6)
    tomorrow = today + timedelta(days=1)
    kpis = row('''
        SELECT (SELECT COUNT(*) FROM orders WHERE created_at >= %s AND created_at < %s) AS today_orders,
               (SELECT COALESCE(SUM(total_amount), 0) FROM orders
                WHERE completed_at >= %s AND completed_at < %s) AS today_revenue,
               (SELECT COUNT(*) FROM orders WHERE status IN ('pending', 'preparing', 'ready')) AS active_orders,
               (SELECT COUNT(*) FROM v_low_stock) AS low_stock_count
    ''', (today, tomorrow, today, tomorrow))
    trend = [{'date': first + timedelta(days=offset), 'order_count': 0, 'revenue': 0} for offset in range(7)]
    by_date = {point['date']: point for point in trend}
    for point in rows('''SELECT DATE(created_at) AS day, COUNT(*) AS order_count FROM orders
                        WHERE created_at >= %s AND created_at < %s GROUP BY DATE(created_at)''', (first, tomorrow)):
        by_date[point['day']]['order_count'] = point['order_count']
    for point in rows('''SELECT DATE(completed_at) AS day, SUM(total_amount) AS revenue FROM orders
                        WHERE completed_at >= %s AND completed_at < %s GROUP BY DATE(completed_at)''', (first, tomorrow)):
        by_date[point['day']]['revenue'] = point['revenue']
    bestsellers = rows('''
        SELECT oi.product_name, SUM(oi.quantity) AS quantity,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM order_items oi JOIN orders o ON o.id = oi.order_id
        WHERE o.completed_at >= %s AND o.completed_at < %s
        GROUP BY oi.product_id, oi.product_name ORDER BY quantity DESC, oi.product_name LIMIT 8
    ''', (first, tomorrow))
    inventory = rows(INGREDIENT_SQL + ' ORDER BY (stock <= low_threshold) DESC, name')
    return jsonify(kpis=kpis, trend=trend, bestsellers=bestsellers, inventory=inventory,
                   staff=staff_counts(first, tomorrow))


@app.get('/api/admin/products')
@guard('admin')
def list_products():
    return jsonify(products=products(admin=True), categories=categories())


def product_payload(payload, current=None):
    current = current or {}
    category_id = integer(payload.get('category_id', current.get('category_id')), '分类编号')
    name = text(payload.get('name', current.get('name')), '商品名称', 80)
    description = text(payload.get('description', current.get('description', '')), '商品说明', 255, optional=True)
    price = amount(payload.get('price', current.get('price')), '商品价格', 2, Decimal('99999999.99'), positive=True)
    image = text(payload.get('image_path', current.get('image_path', '')), '图片地址', 255, optional=True)
    active = flag(payload.get('active', current.get('active', True)))
    return category_id, name, description, price, image, active


def replace_recipe(product_id, recipe):
    if not isinstance(recipe, list) or len(recipe) > 50:
        raise ApiError('配方需要是原料清单，最多 50 项。')
    quantities = {}
    for item in recipe:
        if not isinstance(item, dict):
            raise ApiError('配方项目无效。')
        ingredient_id = integer(item.get('ingredient_id'), '原料编号')
        if ingredient_id in quantities:
            raise ApiError('配方中不能重复填写同一种原料。')
        quantities[ingredient_id] = amount(item.get('quantity'), '每份原料用量', 3,
                                           Decimal('999999999.999'), positive=True)
    with db().cursor() as cursor:
        cursor.execute('DELETE FROM recipes WHERE product_id = %s', (product_id,))
        if quantities:
            cursor.executemany('INSERT INTO recipes (product_id, ingredient_id, quantity) VALUES (%s, %s, %s)',
                               [(product_id, key, value) for key, value in sorted(quantities.items())])


@app.post('/api/admin/products')
@guard('admin')
def create_product():
    payload = body()
    values = product_payload(payload)
    with transaction():
        product_id = write('''INSERT INTO products (category_id, name, description, price, image_path, active)
                              VALUES (%s, %s, %s, %s, %s, %s)''', values)
        replace_recipe(product_id, payload.get('recipe', []))
    return jsonify(product=products(admin=True, product_id=product_id)[0]), 201


@app.patch('/api/admin/products/<int:product_id>')
@guard('admin')
def update_product(product_id):
    payload = body()
    with transaction():
        current = row('''SELECT category_id, name, COALESCE(description, '') AS description, price,
                                COALESCE(image_path, '') AS image_path, active
                         FROM products WHERE id = %s FOR UPDATE''', (product_id,))
        if current is None:
            raise ApiError('商品不存在。', 404, 'product_not_found')
        current['active'] = bool(current['active'])
        values = product_payload(payload, current)
        write('''UPDATE products SET category_id = %s, name = %s, description = %s, price = %s,
                 image_path = %s, active = %s WHERE id = %s''', (*values, product_id))
        if 'recipe' in payload:
            replace_recipe(product_id, payload['recipe'])
    return jsonify(product=products(admin=True, product_id=product_id)[0])


@app.get('/api/admin/ingredients')
@guard('admin')
def list_ingredients():
    return jsonify(ingredients=rows(INGREDIENT_SQL + ' ORDER BY id'))


@app.get('/api/admin/inventory-logs')
@guard('admin')
def inventory_logs():
    return jsonify(logs=rows('''
        SELECT l.id, i.name AS ingredient_name, i.unit, l.movement_type,
               l.quantity_change AS quantity, l.stock_before AS before_stock,
               l.stock_after AS after_stock, o.order_no, l.created_at
        FROM inventory_logs l JOIN ingredients i ON i.id = l.ingredient_id
        LEFT JOIN orders o ON o.id = l.order_id
        ORDER BY l.created_at DESC, l.id DESC LIMIT 60
    '''))


def ingredient_payload(payload, current=None):
    current = current or {}
    maximum = Decimal('999999999.999')
    name = text(payload.get('name', current.get('name')), '原料名称', 80)
    unit = text(payload.get('unit', current.get('unit')), '单位', 12)
    stock = amount(payload.get('stock', current.get('stock', 0)), '库存', 3, maximum)
    threshold = amount(payload.get('low_threshold', current.get('low_threshold', 0)), '低库存提醒量', 3, maximum)
    return name, unit, stock, threshold


@app.post('/api/admin/ingredients')
@guard('admin')
def create_ingredient():
    ingredient_id = write('INSERT INTO ingredients (name, unit, stock, low_threshold) VALUES (%s, %s, %s, %s)',
                          ingredient_payload(body()))
    return jsonify(ingredient=row(INGREDIENT_SQL + ' WHERE id = %s', (ingredient_id,))), 201


@app.patch('/api/admin/ingredients/<int:ingredient_id>')
@guard('admin')
def update_ingredient(ingredient_id):
    payload = body()
    with transaction():
        current = row(INGREDIENT_SQL + ' WHERE id = %s FOR UPDATE', (ingredient_id,))
        if current is None:
            raise ApiError('原料不存在。', 404, 'ingredient_not_found')
        values = ingredient_payload(payload, current)
        if values[2] < current['stock']:
            raise ApiError('扣减库存由下单流程处理。', 409, 'invalid_stock_adjustment')
        write('UPDATE ingredients SET name = %s, unit = %s, stock = %s, low_threshold = %s WHERE id = %s',
              (*values, ingredient_id))
    return jsonify(ingredient=row(INGREDIENT_SQL + ' WHERE id = %s', (ingredient_id,)))


@app.post('/api/admin/ingredients/<int:ingredient_id>/restock')
@guard('admin')
def restock_ingredient(ingredient_id):
    quantity = amount(body().get('quantity'), '补货数量', 3, Decimal('999999999.999'), positive=True)
    with transaction():
        if row('SELECT id FROM ingredients WHERE id = %s FOR UPDATE', (ingredient_id,)) is None:
            raise ApiError('原料不存在。', 404, 'ingredient_not_found')
        write('UPDATE ingredients SET stock = stock + %s WHERE id = %s', (quantity, ingredient_id))
    return jsonify(ingredient=row(INGREDIENT_SQL + ' WHERE id = %s', (ingredient_id,)))


CUSTOMER_SQL = '''SELECT c.id, c.user_id, c.name, COALESCE(c.phone, '') AS phone, u.username, u.active
                  FROM customers c JOIN users u ON u.id = c.user_id'''
EMPLOYEE_SQL = '''SELECT e.id, e.user_id, v.employee_no, v.name, v.gender, COALESCE(v.phone, '') AS phone,
                         v.position, u.username, u.role, u.active
                  FROM v_employee_info v JOIN employees e ON e.employee_no = v.employee_no
                  JOIN users u ON u.id = e.user_id'''


def account_record(record):
    record['active'] = bool(record['active'])
    return record


@app.get('/api/admin/customers')
@guard('admin')
def list_customers():
    return jsonify(customers=[account_record(value) for value in rows(CUSTOMER_SQL + ' ORDER BY c.id')])


@app.patch('/api/admin/customers/<int:customer_id>')
@guard('admin')
def update_customer(customer_id):
    payload = body()
    with transaction():
        current = row(CUSTOMER_SQL + ' WHERE c.id = %s FOR UPDATE', (customer_id,))
        if current is None:
            raise ApiError('顾客不存在。', 404, 'customer_not_found')
        name = text(payload.get('name', current['name']), '顾客姓名', 80)
        phone = text(payload.get('phone', current['phone']), '联系电话', 24, optional=True)
        active = flag(payload.get('active', bool(current['active'])))
        write('UPDATE customers SET name = %s, phone = %s WHERE id = %s', (name, phone, customer_id))
        write('UPDATE users SET active = %s WHERE id = %s', (active, current['user_id']))
    return jsonify(customer=account_record(row(CUSTOMER_SQL + ' WHERE c.id = %s', (customer_id,))))


@app.get('/api/admin/employees')
@guard('admin')
def list_employees():
    return jsonify(employees=[account_record(value) for value in rows(EMPLOYEE_SQL + ' ORDER BY e.employee_no')])


@app.patch('/api/admin/employees/<int:employee_id>')
@guard('admin')
def update_employee(employee_id):
    payload = body()
    with transaction():
        current = row('''SELECT e.user_id, e.employee_no, e.name, COALESCE(e.gender, '') AS gender,
                                COALESCE(e.phone, '') AS phone, e.position, u.active
                         FROM employees e JOIN users u ON u.id = e.user_id WHERE e.id = %s FOR UPDATE''',
                      (employee_id,))
        if current is None:
            raise ApiError('员工不存在。', 404, 'employee_not_found')
        employee_no = text(payload.get('employee_no', current['employee_no']), '员工工号', 16)
        name = text(payload.get('name', current['name']), '员工姓名', 80)
        gender = text(payload.get('gender', current['gender']), '性别', 12, optional=True)
        phone = text(payload.get('phone', current['phone']), '联系电话', 24, optional=True)
        position = text(payload.get('position', current['position']), '岗位', 40)
        active = flag(payload.get('active', bool(current['active'])))
        if not active and current['user_id'] == g.user['id']:
            raise ApiError('管理员不能停用当前登录账号。', 409, 'self_disable')
        write('''UPDATE employees SET employee_no = %s, name = %s, gender = %s, phone = %s,
                 position = %s WHERE id = %s''', (employee_no, name, gender or None, phone, position, employee_id))
        write('UPDATE users SET active = %s WHERE id = %s', (active, current['user_id']))
    return jsonify(employee=account_record(row(EMPLOYEE_SQL + ' WHERE e.id = %s', (employee_id,))))


@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def frontend(path):
    if path == 'api' or path.startswith('api/'):
        raise ApiError('接口不存在。', 404, 'route_not_found')
    if (DIST / path).is_file():
        return send_from_directory(DIST, path)
    if (DIST / 'index.html').is_file() and (not path or not Path(path).suffix):
        return send_from_directory(DIST, 'index.html')
    raise ApiError('页面不存在。', 404, 'page_not_found')


if __name__ == '__main__':
    app.run(host=os.environ.get('APP_HOST', '127.0.0.1'),
            port=int(os.environ.get('APP_PORT', '5000')))
