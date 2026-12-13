"""Pruebas adicionales de seguridad, estados, validaciones y trazabilidad."""
from app.db import get_db
from conftest import signed_client, post, product, order


def test_catalog_read_for_each_role(app, admin):
    assert product(admin, 'CAT-01', initial_stock=6).status_code == 201
    for who in ('vendedor', 'bodega'):
        c, _ = signed_client(app, who)
        r = c.get('/api/products')
        assert r.status_code == 200
        assert r.json['products'][0]['stock'] == 6
    assert app.test_client().get('/api/products').status_code == 401


def test_product_input_rejected(admin):
    bad = post(admin, '/products', {'sku':'ABC !','name':'Test','price':'1500','initial_stock':0})
    assert bad.status_code == 400
    assert product(admin, 'NORMAL-01', initial_stock=-1).status_code == 400
    assert product(admin, 'NORMAL-02', price='14.999').status_code == 400


def test_products_search(admin):
    assert product(admin, 'BUS-01',initial_stock=2).status_code == 201
    response = admin[0].get('/api/products?q=bus-01')
    assert response.status_code == 200
    assert len(response.json['products']) == 1
    assert response.json['products'][0]['sku'] == 'BUS-01'


def test_inventory_positive_adjustment(app, admin):
    pid = product(admin,'ENT-01',initial_stock=1).json['product']['id']
    bodega = signed_client(app,'bodega')
    r = post(bodega,f'/products/{pid}/adjustments',{'delta':7,'reason':'Recepción de proveedor'})
    assert r.status_code == 200
    assert r.json['product']['stock'] == 8
    assert admin[0].get('/api/movements').json['movements'][0]['actor'] == 'bodega'


def test_order_requires_positive_quantity(admin):
    pid = product(admin,'VALID-01').json['product']['id']
    assert post(admin,'/orders',{'items':[{'product_id':pid,'quantity':0}]}).status_code == 400
    assert admin[0].get('/api/orders').json['orders'] == []


def test_order_state_history(app, admin):
    pid=product(admin,'EST-01',initial_stock=4).json['product']['id']
    oid=order(admin,(pid,2)).json['order']['id']
    assert post(admin,f'/orders/{oid}/confirm').status_code == 200
    orders=admin[0].get('/api/orders').json['orders']
    assert orders[0]['id']==oid and orders[0]['status']=='confirmado'
    with app.app_context():
        events=get_db().execute('SELECT new_status FROM order_events WHERE order_id=? ORDER BY id',(oid,)).fetchall()
        assert [x['new_status'] for x in events]==['pendiente','confirmado']


def test_pending_cannot_be_delivered(admin):
    pid=product(admin,'DEL-01').json['product']['id']
    oid=order(admin,(pid,1)).json['order']['id']
    assert post(admin,f'/orders/{oid}/deliver').status_code == 409
    assert admin[0].get('/api/orders').json['orders'][0]['status']=='pendiente'


def test_movements_sorted_and_restricted(app, admin):
    pid=product(admin,'AUD-01',initial_stock=5).json['product']['id']
    assert post(admin,f'/products/{pid}/adjustments',{'delta':1,'reason':'Conteo verificado'}).status_code==200
    moves=admin[0].get('/api/movements').json['movements']
    assert moves[0]['reason']=='Conteo verificado' and moves[0]['actor']=='admin'
    assert moves[0]['id']>moves[1]['id']
    assert app.test_client().get('/api/movements').status_code==401
    seller=signed_client(app,'vendedor')
    assert seller[0].get('/api/movements').status_code==403


def test_unauthorized_user_cannot_cancel_or_adjust(app, admin):
    pid=product(admin,'PER-01',initial_stock=5).json['product']['id']
    oid=order(admin,(pid,2)).json['order']['id']
    seller=signed_client(app,'vendedor')
    assert post(seller,f'/orders/{oid}/cancel').status_code==403
    assert post(seller,f'/products/{pid}/adjustments',{'delta':-1,'reason':'Error'}).status_code==403
    assert admin[0].get('/api/products').json['products'][0]['stock']==5


def test_bad_csrf_after_login(app):
    c, _=signed_client(app,'admin')
    response=c.post('/api/products',json={'sku':'P'},headers={'X-CSRF-Token':'incorrecto'})
    assert response.status_code==403


def test_cancel_confirmed_does_not_decrease_on_second_attempt(admin):
    pid=product(admin,'CAN-01',initial_stock=7).json['product']['id']
    oid=order(admin,(pid,2)).json['order']['id']
    assert post(admin,f'/orders/{oid}/confirm').status_code==200
    assert post(admin,f'/orders/{oid}/cancel').status_code==200
    assert post(admin,f'/orders/{oid}/cancel').status_code==409
    assert admin[0].get('/api/products').json['products'][0]['stock']==7


def test_duplicate_username_rejected(admin):
    first={'username':'nuevoqa','password':'Password123!','role':'bodega'}
    assert post(admin,'/users',first).status_code==201
    assert post(admin,'/users',first).status_code==409


def test_order_snapshot_keeps_price(admin):
    pid=product(admin,'PRC-01',initial_stock=3,price='3100').json['product']['id']
    oid=order(admin,(pid,2)).json['order']['id']
    detail=admin[0].get('/api/orders').json['orders'][0]
    assert detail['id']==oid
    assert detail['total']=='6200.00'


def test_request_requires_valid_json(admin):
    c,t=admin
    assert c.post('/api/orders',data='abc',headers={'X-CSRF-Token':t,'Content-Type':'application/json'}).status_code==400
