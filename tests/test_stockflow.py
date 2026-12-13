from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.db import get_db
from conftest import order, post, product, signed_client


def test_authentication_and_permissions(app, client):
    assert client.get('/api/products').status_code == 401
    token = client.get('/api/session').json['csrf_token']
    assert client.post('/api/auth/login', json={'username': 'admin', 'password': 'wrong'},
                       headers={'X-CSRF-Token': token}).status_code == 401
    sales = signed_client(app, 'vendedor')
    assert product(sales).status_code == 403
    assert sales[0].get('/api/movements').status_code == 403
    assert post(sales, '/users', {'username': 'x', 'role': 'bodega', 'password': '12345678'}).status_code == 403


def test_csrf_rejects_write_without_token(admin):
    client, _ = admin
    assert client.post('/api/products', json={'sku': 'X'}).status_code == 403


def test_unique_sku_case_insensitive(admin):
    assert product(admin).status_code == 201
    assert product(admin, 'cafe-001').status_code == 409


def test_reject_negative_inventory_and_audit_actor(admin):
    p = product(admin, initial_stock=3).json['product']['id']
    assert post(admin, f'/products/{p}/adjustments', {'delta': -4, 'reason': 'Conteo'}).status_code == 409
    response = post(admin, f'/products/{p}/adjustments', {'delta': -2, 'reason': 'Conteo físico'})
    assert response.status_code == 200
    assert response.json['product']['stock'] == 1
    movements = admin[0].get('/api/movements').json['movements']
    assert movements[0]['actor'] == 'admin'
    assert movements[0]['reason'] == 'Conteo físico'
    assert movements[0]['delta'] == -2


def test_create_draft_does_not_discount_and_confirmation_once(admin):
    pid = product(admin, initial_stock=6).json['product']['id']
    oid = order(admin, (pid, 4)).json['order']['id']
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 6
    assert post(admin, f'/orders/{oid}/confirm').status_code == 200
    assert post(admin, f'/orders/{oid}/confirm').status_code == 409
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 2
    with admin[0].application.app_context():
        rows = get_db().execute('SELECT delta FROM inventory_movements WHERE order_id=?', (oid,)).fetchall()
        assert [r['delta'] for r in rows] == [-4]


def test_atomic_order_no_partial_stock_deduction(admin):
    p1 = product(admin, 'UNO', 10).json['product']['id']
    p2 = product(admin, 'DOS', 1).json['product']['id']
    oid = order(admin, (p1, 5), (p2, 2)).json['order']['id']
    response = post(admin, f'/orders/{oid}/confirm')
    assert response.status_code == 409
    products = {p['id']:p['stock'] for p in admin[0].get('/api/products').json['products']}
    assert products == {p1:10, p2:1}
    assert admin[0].get('/api/orders').json['orders'][0]['status'] == 'pendiente'


def test_cancel_confirmed_restores_exactly_once(app, admin):
    pid = product(admin, initial_stock=10).json['product']['id']
    oid = order(admin, (pid, 7)).json['order']['id']
    assert post(admin, f'/orders/{oid}/confirm').status_code == 200
    warehouse = signed_client(app, 'bodega')
    assert post(warehouse, f'/orders/{oid}/cancel').status_code == 200
    assert post(warehouse, f'/orders/{oid}/cancel').status_code == 409
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 10
    movements = admin[0].get('/api/movements').json['movements']
    assert movements[0]['delta'] == 7
    assert movements[0]['actor'] == 'bodega'


def test_cancel_pending_does_not_create_inventory_movement(admin):
    pid = product(admin, initial_stock=10).json['product']['id']
    oid = order(admin, (pid, 2)).json['order']['id']
    assert post(admin, f'/orders/{oid}/cancel').status_code == 200
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 10
    with admin[0].application.app_context():
        count = get_db().execute('SELECT COUNT(*) AS n FROM inventory_movements WHERE order_id=?', (oid,)).fetchone()['n']
        assert count == 0


def test_delivered_order_cannot_be_canceled(app, admin):
    pid = product(admin, initial_stock=3).json['product']['id']
    oid = order(admin, (pid, 1)).json['order']['id']
    assert post(admin, f'/orders/{oid}/confirm').status_code == 200
    warehouse = signed_client(app, 'bodega')
    assert post(warehouse, f'/orders/{oid}/deliver').status_code == 200
    assert post(warehouse, f'/orders/{oid}/cancel').status_code == 409
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 2


def test_sales_can_confirm_warehouse_can_deliver(app, admin):
    pid = product(admin).json['product']['id']
    sales = signed_client(app,'vendedor')
    warehouse = signed_client(app,'bodega')
    oid = order(sales, (pid,3)).json['order']['id']
    assert post(warehouse, f'/orders/{oid}/confirm').status_code == 403
    assert post(sales, f'/orders/{oid}/confirm').status_code == 200
    assert post(sales, f'/orders/{oid}/deliver').status_code == 403
    assert post(warehouse, f'/orders/{oid}/deliver').status_code == 200


def test_simultaneous_confirmations_only_one_wins(app, admin):
    pid = product(admin, initial_stock=1).json['product']['id']
    orders = [order(admin,(pid,1)).json['order']['id'] for _ in range(2)]
    barrier = Barrier(2)
    def confirm(oid):
        local = signed_client(app, 'vendedor')
        barrier.wait()
        return post(local, f'/orders/{oid}/confirm').status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(confirm, orders))
    assert sorted(results) == [200,409]
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 0


def test_multiple_order_lines_and_duplicate_product_are_merged(admin):
    pid = product(admin, initial_stock=8).json['product']['id']
    oid = order(admin, (pid,2),(pid,3)).json['order']['id']
    result = post(admin,f'/orders/{oid}/confirm')
    assert result.status_code == 200
    assert result.json['order']['items'][0]['quantity'] == 5
    assert admin[0].get('/api/products').json['products'][0]['stock'] == 3
