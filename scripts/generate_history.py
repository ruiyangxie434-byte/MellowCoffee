"""为已经初始化的本机演示库导入结转历史，用于经营趋势和员工统计。"""

import argparse
from datetime import datetime, time, timedelta
from decimal import Decimal
from getpass import getpass
import os
from pathlib import Path
import random

from dotenv import load_dotenv
import pymysql
from pymysql.cursors import DictCursor


PREFIX = 'DEMO-HISTORY-'


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, help='已初始化的一次性本机演示库名')
    parser.add_argument('--days', type=int, default=14, help='历史天数，允许 7 至 180 天')
    parser.add_argument('--admin-user', help='另指定数据库管理员账号，交互输入密码')
    parser.add_argument('--apply', action='store_true', help='确认写入演示库，默认只预览')
    args = parser.parse_args()
    if not 7 <= args.days <= 180:
        parser.error('--days 必须在 7 至 180 之间。')
    return args


def generate_orders(last_day, days, products, employee_pool, existing):
    for offset in range(days - 1, -1, -1):
        day = last_day - timedelta(days=offset)
        date_tag = day.strftime('%Y%m%d')
        rng = random.Random(int(date_tag))
        count = rng.randint(4, 7) if day.weekday() >= 5 else rng.randint(5, 10)
        opening = datetime.combine(day, time(9, 15))

        for position in range(count):
            order_no = f'{PREFIX}{date_tag}-{position + 1:02d}'
            created = opening + timedelta(minutes=position * (480 // count) + rng.randint(0, 20))
            started = created + timedelta(minutes=rng.randint(1, 3))
            prepared = started + timedelta(minutes=rng.randint(3, 8))
            completed = prepared + timedelta(minutes=rng.randint(1, 7))
            employee = rng.choice(employee_pool)
            selected = rng.sample(products, rng.randint(1, min(3, len(products))))
            items = [(product['id'], product['name'], rng.choice((1, 1, 1, 2, 3)), product['price'])
                     for product in selected]

            # Advance the generator identically on a retry, even for already imported orders.
            if order_no not in existing:
                yield order_no, created, started, prepared, completed, employee, items


def insert_order(cursor, customer_id, generated_order):
    order_no, created, started, prepared, completed, employee, items = generated_order
    total = sum((quantity * price for _, _, quantity, price in items), Decimal('0.00'))
    cursor.execute(
        'INSERT INTO orders (order_no, customer_id, total_amount, created_at) VALUES (%s, %s, %s, %s)',
        (order_no, customer_id, total, created),
    )
    order_id = cursor.lastrowid
    cursor.executemany(
        '''INSERT INTO order_items (order_id, product_id, product_name, quantity, unit_price)
           VALUES (%s, %s, %s, %s, %s)''',
        [(order_id, *item) for item in items],
    )
    cursor.execute(
        "UPDATE orders SET status='preparing', prepared_by=%s, started_at=%s WHERE id=%s",
        (employee, started, order_id),
    )
    cursor.execute("UPDATE orders SET status='ready', prepared_at=%s WHERE id=%s", (prepared, order_id))
    cursor.execute("UPDATE orders SET status='completed', completed_at=%s WHERE id=%s", (completed, order_id))
    cursor.execute(
        '''UPDATE order_status_logs
           SET created_at=CASE current_status
               WHEN 'preparing' THEN %s WHEN 'ready' THEN %s WHEN 'completed' THEN %s ELSE created_at END
           WHERE order_id=%s''',
        (started, prepared, completed, order_id),
    )


def run(connection, args):
    with connection.cursor() as cursor:
        if args.apply:
            # Scoped to this database. Closing the connection releases the lock.
            cursor.execute("SELECT GET_LOCK(CONCAT('mellow.history.', MD5(DATABASE())), 5) AS acquired")
            if cursor.fetchone()['acquired'] != 1:
                raise ValueError('当前已有历史导入操作，请稍后重试。')

        cursor.execute('''SELECT CURRENT_DATE() AS today,
            (SELECT MIN(created_at) FROM orders WHERE order_no NOT LIKE %s) AS first_order,
            (SELECT MIN(created_at) FROM inventory_logs) AS first_inventory''', (PREFIX + '%',))
        dates = cursor.fetchone()
        boundaries = [dates['today']]
        boundaries.extend(dates[key].date() for key in ('first_order', 'first_inventory') if dates[key])
        # These fixtures represent transactions settled before this database began tracking inventory.
        last_day = min(boundaries) - timedelta(days=1)

        cursor.execute('''SELECT c.id FROM customers c JOIN users u ON u.id=c.user_id
                          WHERE u.username='customer' AND u.role='customer' AND u.active=TRUE''')
        customer = cursor.fetchone()
        cursor.execute('''SELECT p.id, p.name, p.price FROM products p
                          WHERE p.active=TRUE AND EXISTS (SELECT 1 FROM recipes r WHERE r.product_id=p.id)
                          ORDER BY p.id''')
        products = cursor.fetchall()
        cursor.execute('''SELECT e.id, u.role FROM employees e JOIN users u ON u.id=e.user_id
                          WHERE u.role IN ('kitchen', 'admin') AND u.active=TRUE ORDER BY e.id''')
        employee_pool = [e['id'] for e in cursor.fetchall() for _ in range(4 if e['role'] == 'kitchen' else 1)]
        if not customer or not products or not employee_pool:
            raise ValueError('请先导入完整的演示账号、商品和配方。')

        cursor.execute('SELECT order_no FROM orders WHERE order_no LIKE %s', (PREFIX + '%',))
        existing = {row['order_no'] for row in cursor.fetchall()}
        new_orders = list(generate_orders(last_day, args.days, products, employee_pool, existing))
        if args.apply:
            for generated_order in new_orders:
                insert_order(cursor, customer['id'], generated_order)
            connection.commit()

    start_day = last_day - timedelta(days=args.days - 1)
    action = '已导入' if args.apply else '预计导入'
    print(f'{args.database}  {start_day} 至 {last_day}  {action} {len(new_orders)} 笔已完成订单。')
    print('历史为库存启用前的结转样例，当前库存和库存流水保持原值。')


def main():
    args = parse_args()
    load_dotenv(Path(__file__).resolve().parents[1] / '.env')
    host = os.environ.get('DB_HOST', '127.0.0.1')
    if host.lower() not in ('localhost', '127.0.0.1', '::1'):
        raise SystemExit('历史生成仅接受本机数据库地址。')
    password = getpass('数据库管理员密码：') if args.admin_user else os.environ.get('DB_PASSWORD', '')

    try:
        with pymysql.connect(
            host=host, port=int(os.environ.get('DB_PORT', '3306')),
            user=args.admin_user or os.environ.get('DB_USER', 'mellow_app'), password=password,
            database=args.database, charset='utf8mb4', autocommit=False,
            cursorclass=DictCursor, connect_timeout=5,
        ) as connection:
            try:
                run(connection, args)
            except BaseException:
                connection.rollback()
                raise
    except (pymysql.MySQLError, ValueError) as error:
        raise SystemExit(f'历史导入未完成。{error}') from error


if __name__ == '__main__':
    main()
