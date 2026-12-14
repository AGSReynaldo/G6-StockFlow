import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db, init_db


@pytest.fixture
def app(tmp_path):
    application = create_app({
        'TESTING': True,
        'DATABASE': str(tmp_path / 'stockflow_test.sqlite'),
        'SECRET_KEY': 'test-secret-key-only',
    })
    with application.app_context():
        init_db()
        db = get_db()
        for username, role in [('admin', 'administrador'), ('bodega', 'bodega'), ('vendedor', 'ventas')]:
            db.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',
                       (username, generate_password_hash('Pass1234!'), role))
    return application


@pytest.fixture
def client(app):
    return app.test_client()


def signed_client(app, username='admin'):
    c = app.test_client()
    token = c.get('/api/session').json['csrf_token']
    response = c.post('/api/auth/login', json={'username': username, 'password': 'Pass1234!'},
                      headers={'X-CSRF-Token': token})
    assert response.status_code == 200
    token = c.get('/api/session').json['csrf_token']
    return c, token


@pytest.fixture
def admin(app):
    return signed_client(app)


def post(client_token, path, data=None):
    client, token = client_token
    return client.post('/api' + path, json={} if data is None else data, headers={'X-CSRF-Token': token})


def product(client_token, sku='CAFE-001', initial_stock=10, price='4500.00'):
    return post(client_token, '/products',
                {'sku': sku, 'name': 'Café de altura', 'category': 'Café', 'price': price,
                 'initial_stock': initial_stock})


def order(client_token, *items):
    return post(client_token, '/orders', {'items': [{'product_id': pid, 'quantity': qty}
                                                   for pid, qty in items]})
