"""StockFlow: Flask app factory and REST API for Nativa Market S.A."""
from __future__ import annotations

import os
import re
import secrets
import sqlite3
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path

import click
from flask import Flask, abort, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, init_app as init_db_app, init_db, write_transaction


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400):
        self.message, self.status = message, status
        super().__init__(message)


def payload():
    value = request.get_json(silent=True)
    if not isinstance(value, dict):
        raise ApiError('Se requiere un objeto JSON válido.')
    return value


def required_string(value, field, max_length=150):
    if not isinstance(value, str) or not value.strip():
        raise ApiError(f'{field} es obligatorio.')
    result = value.strip()
    if len(result) > max_length:
        raise ApiError(f'{field} excede {max_length} caracteres.')
    return result


def positive_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ApiError(f'{field} debe ser un entero positivo.')
    return value


def nonzero_int(value, field):
    if isinstance(value, bool) or not isinstance(value, int) or value == 0:
        raise ApiError(f'{field} debe ser un entero distinto de cero.')
    return value


def parse_price(value):
    try:
        if isinstance(value, bool):
            raise InvalidOperation
        price = Decimal(str(value))
        if not price.is_finite() or price < 0 or price.as_tuple().exponent < -2:
            raise InvalidOperation
        cents = int(price * 100)
        if cents > 10**14:
            raise InvalidOperation
        return cents
    except (InvalidOperation, TypeError, ValueError):
        raise ApiError('El precio debe ser un número no negativo, con máximo dos decimales.')


def serialize_product(row):
    return {
        'id': row['id'], 'sku': row['sku'], 'name': row['name'],
        'category': row['category'], 'price': f"{row['price_cents']/100:.2f}",
        'stock': row['stock'], 'active': bool(row['active']),
    }


def session_user():
    if not hasattr(g, 'current_user'):
        uid = session.get('user_id')
        g.current_user = get_db().execute(
            'SELECT id, username, role FROM users WHERE id=?', (uid,)
        ).fetchone() if uid else None
    return g.current_user


def roles_allowed(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            user = session_user()
            if user is None:
                raise ApiError('Debés iniciar sesión.', 401)
            if roles and user['role'] not in roles:
                raise ApiError('No tenés permiso para esta operación.', 403)
            return fn(*args, **kwargs)
        return wrapped
    return decorator


def order_detail(db, order_id):
    row = db.execute('''SELECT o.id, o.status, o.created_by, u.username AS creator,
                        o.created_at, o.updated_at FROM orders o
                        JOIN users u ON u.id=o.created_by WHERE o.id=?''', (order_id,)).fetchone()
    if row is None:
        raise ApiError('Pedido no encontrado.', 404)
    items = db.execute('''SELECT oi.product_id, p.sku, p.name, oi.quantity,
                          oi.unit_price_cents FROM order_items oi
                          JOIN products p ON p.id=oi.product_id WHERE oi.order_id=?
                          ORDER BY oi.product_id''', (order_id,)).fetchall()
    return {
        'id': row['id'], 'status': row['status'], 'created_by': row['created_by'],
        'creator': row['creator'], 'created_at': row['created_at'],
        'updated_at': row['updated_at'],
        'items': [dict(product_id=x['product_id'], sku=x['sku'], name=x['name'],
                       quantity=x['quantity'], unit_price=f"{x['unit_price_cents']/100:.2f}") for x in items],
        'total': f"{sum(x['unit_price_cents']*x['quantity'] for x in items)/100:.2f}",
    }


def set_order_status(db, order_id, old, new, user_id, note):
    result = db.execute('''UPDATE orders SET status=?,
                           updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')
                           WHERE id=? AND status=?''', (new, order_id, old))
    if result.rowcount != 1:
        raise ApiError('El estado del pedido cambió. Actualizá la lista.', 409)
    db.execute('''INSERT INTO order_events(order_id,previous_status,new_status,actor_id,note)
                  VALUES(?,?,?,?,?)''', (order_id, old, new, user_id, note))


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        SECRET_KEY=os.environ.get('STOCKFLOW_SECRET_KEY') or secrets.token_hex(32),
        DATABASE=str(Path(app.instance_path) / 'stockflow.sqlite'),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        JSON_AS_ASCII=False,
    )
    if test_config:
        app.config.update(test_config)
    Path(app.config['DATABASE']).parent.mkdir(parents=True, exist_ok=True)
    init_db_app(app)

    @app.errorhandler(ApiError)
    def known_error(err):
        return jsonify(error=err.message), err.status

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith('/api/'):
            return jsonify(error='Recurso no encontrado.'), 404
        return render_template('index.html'), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify(error='Método HTTP no permitido.'), 405

    @app.errorhandler(sqlite3.IntegrityError)
    def integrity_error(_err):
        return jsonify(error='Hay datos repetidos o una regla de integridad incumplida.'), 409

    @app.before_request
    def verify_csrf():
        # No se modifica el servidor desde GET. Protege las operaciones con sesión.
        if request.path.startswith('/api/') and request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            expected = session.get('csrf_token', '')
            received = request.headers.get('X-CSRF-Token', '')
            if not expected or not secrets.compare_digest(expected, received):
                raise ApiError('Token de seguridad inválido. Recargá la página.', 403)

    @app.get('/')
    def index():
        return render_template('index.html')

    @app.get('/api/session')
    def current_session():
        token = session.setdefault('csrf_token', secrets.token_urlsafe(32))
        user = session_user()
        return jsonify(csrf_token=token,
                       user=dict(id=user['id'], username=user['username'], role=user['role']) if user else None)

    @app.post('/api/auth/login')
    def login():
        body = payload()
        username = required_string(body.get('username'), 'Usuario', 60)
        password = body.get('password')
        if not isinstance(password, str):
            raise ApiError('Usuario o contraseña incorrectos.', 401)
        user = get_db().execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        if not user or not check_password_hash(user['password_hash'], password):
            raise ApiError('Usuario o contraseña incorrectos.', 401)
        session.clear()
        session['user_id'] = user['id']
        session['csrf_token'] = secrets.token_urlsafe(32)
        session.permanent = True
        return jsonify(message='Sesión iniciada.')

    @app.post('/api/auth/logout')
    @roles_allowed()
    def logout():
        session.clear()
        return jsonify(message='Sesión cerrada.')

    @app.get('/api/products')
    @roles_allowed()
    def products_list():
        query = request.args.get('q', '').strip()[:100]
        if query:
            rows = get_db().execute('''SELECT * FROM products WHERE sku LIKE ? OR name LIKE ?
                                       ORDER BY name, id LIMIT 2000''', (f'%{query}%', f'%{query}%')).fetchall()
        else:
            rows = get_db().execute('SELECT * FROM products ORDER BY name,id LIMIT 2000').fetchall()
        return jsonify(products=[serialize_product(row) for row in rows])

    @app.post('/api/products')
    @roles_allowed('administrador', 'bodega')
    def create_product():
        body = payload()
        sku = required_string(body.get('sku'), 'Código', 40).upper()
        if not re.fullmatch(r'[A-Z0-9][A-Z0-9_-]*', sku):
            raise ApiError('El código solo admite letras, números, guion y guion bajo.')
        name = required_string(body.get('name'), 'Nombre', 120)
        category = str(body.get('category') or '').strip()[:80]
        cents = parse_price(body.get('price'))
        initial = body.get('initial_stock', 0)
        if isinstance(initial, bool) or not isinstance(initial, int) or initial < 0:
            raise ApiError('El inventario inicial debe ser un entero no negativo.')
        with write_transaction() as db:
            cur = db.execute('''INSERT INTO products(sku,name,category,price_cents,stock)
                                VALUES(?,?,?,?,?)''', (sku, name, category, cents, initial))
            if initial:
                db.execute('''INSERT INTO inventory_movements(product_id,delta,reason,actor_id)
                              VALUES(?,?,?,?)''', (cur.lastrowid, initial, 'Existencia inicial', session_user()['id']))
            result = db.execute('SELECT * FROM products WHERE id=?', (cur.lastrowid,)).fetchone()
        return jsonify(product=serialize_product(result)), 201

    @app.post('/api/products/<int:product_id>/adjustments')
    @roles_allowed('administrador', 'bodega')
    def adjust_product(product_id):
        body = payload()
        delta = nonzero_int(body.get('delta'), 'Ajuste')
        reason = required_string(body.get('reason'), 'Motivo', 200)
        with write_transaction() as db:
            row = db.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone()
            if not row:
                raise ApiError('Producto no encontrado.', 404)
            if db.execute('''UPDATE products SET stock=stock+? WHERE id=? AND stock+?>=0''',
                          (delta, product_id, delta)).rowcount != 1:
                raise ApiError('El ajuste dejaría inventario negativo.', 409)
            db.execute('''INSERT INTO inventory_movements(product_id,delta,reason,actor_id)
                          VALUES(?,?,?,?)''', (product_id, delta, reason, session_user()['id']))
            result = db.execute('SELECT * FROM products WHERE id=?', (product_id,)).fetchone()
        return jsonify(product=serialize_product(result))

    @app.get('/api/orders')
    @roles_allowed()
    def orders_list():
        db = get_db()
        ids = db.execute('SELECT id FROM orders ORDER BY id DESC LIMIT 1500').fetchall()
        return jsonify(orders=[order_detail(db, row['id']) for row in ids])

    @app.post('/api/orders')
    @roles_allowed('administrador', 'ventas')
    def create_order():
        body = payload()
        requested = body.get('items')
        if not isinstance(requested, list) or not requested or len(requested) > 100:
            raise ApiError('Agregá entre 1 y 100 productos al pedido.')
        items = {}
        for item in requested:
            if not isinstance(item, dict):
                raise ApiError('Cada línea debe ser un objeto JSON.')
            product_id = positive_int(item.get('product_id'), 'ID de producto')
            qty = positive_int(item.get('quantity'), 'Cantidad')
            items[product_id] = items.get(product_id, 0) + qty
            if items[product_id] > 1_000_000:
                raise ApiError('Cantidad fuera de rango.')
        with write_transaction() as db:
            products = {}
            for product_id in items:
                row = db.execute('SELECT id,price_cents,active FROM products WHERE id=?', (product_id,)).fetchone()
                if row is None or not row['active']:
                    raise ApiError(f'El producto #{product_id} no está disponible.', 409)
                products[product_id] = row
            cur = db.execute('INSERT INTO orders(created_by) VALUES(?)', (session_user()['id'],))
            order_id = cur.lastrowid
            for product_id, qty in items.items():
                db.execute('''INSERT INTO order_items(order_id,product_id,quantity,unit_price_cents)
                              VALUES(?,?,?,?)''', (order_id, product_id, qty, products[product_id]['price_cents']))
            db.execute('''INSERT INTO order_events(order_id,new_status,actor_id,note)
                          VALUES(?,?,?,?)''', (order_id, 'pendiente', session_user()['id'], 'Creación de pedido'))
            result = order_detail(db, order_id)
        return jsonify(order=result), 201

    @app.post('/api/orders/<int:order_id>/confirm')
    @roles_allowed('administrador', 'ventas')
    def confirm_order(order_id):
        with write_transaction() as db:
            order = db.execute('SELECT * FROM orders WHERE id=?', (order_id,)).fetchone()
            if order is None:
                raise ApiError('Pedido no encontrado.', 404)
            if order['status'] != 'pendiente':
                raise ApiError('Solo se puede confirmar un pedido pendiente.', 409)
            lines = db.execute('SELECT product_id,quantity FROM order_items WHERE order_id=?', (order_id,)).fetchall()
            # Validate all lines before applying any change, then recheck in guarded UPDATE.
            for line in lines:
                product = db.execute('SELECT stock,active,sku FROM products WHERE id=?', (line['product_id'],)).fetchone()
                if product is None or not product['active'] or product['stock'] < line['quantity']:
                    raise ApiError(f"Inventario insuficiente o producto inactivo: {product['sku'] if product else line['product_id']}.", 409)
            for line in lines:
                cur = db.execute('''UPDATE products SET stock=stock-?
                                  WHERE id=? AND stock>=?''',
                                 (line['quantity'], line['product_id'], line['quantity']))
                if cur.rowcount != 1:
                    raise ApiError('Inventario insuficiente; pedido sin confirmar.', 409)
                db.execute('''INSERT INTO inventory_movements(product_id,delta,reason,actor_id,order_id)
                              VALUES(?,?,?,?,?)''',
                           (line['product_id'], -line['quantity'], 'Confirmación de pedido', session_user()['id'], order_id))
            set_order_status(db, order_id, 'pendiente', 'confirmado', session_user()['id'], 'Stock descontado una vez')
            result = order_detail(db, order_id)
        return jsonify(order=result)

    @app.post('/api/orders/<int:order_id>/cancel')
    @roles_allowed('administrador', 'bodega')
    def cancel_order(order_id):
        with write_transaction() as db:
            order = db.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone()
            if order is None:
                raise ApiError('Pedido no encontrado.', 404)
            if order['status'] not in ('pendiente', 'confirmado'):
                raise ApiError('Solo se pueden cancelar pedidos pendientes o confirmados.', 409)
            if order['status'] == 'confirmado':
                lines = db.execute('SELECT product_id,quantity FROM order_items WHERE order_id=?', (order_id,)).fetchall()
                for line in lines:
                    db.execute('UPDATE products SET stock=stock+? WHERE id=?', (line['quantity'], line['product_id']))
                    db.execute('''INSERT INTO inventory_movements(product_id,delta,reason,actor_id,order_id)
                                  VALUES(?,?,?,?,?)''',
                               (line['product_id'], line['quantity'], 'Cancelación: devolución de stock',
                                session_user()['id'], order_id))
            set_order_status(db, order_id, order['status'], 'cancelado', session_user()['id'], 'Pedido cancelado')
            result = order_detail(db, order_id)
        return jsonify(order=result)

    @app.post('/api/orders/<int:order_id>/deliver')
    @roles_allowed('administrador', 'bodega')
    def deliver_order(order_id):
        with write_transaction() as db:
            order = db.execute('SELECT status FROM orders WHERE id=?', (order_id,)).fetchone()
            if order is None:
                raise ApiError('Pedido no encontrado.', 404)
            if order['status'] != 'confirmado':
                raise ApiError('Solo se pueden entregar pedidos confirmados.', 409)
            set_order_status(db, order_id, 'confirmado', 'entregado', session_user()['id'], 'Pedido entregado')
            result = order_detail(db, order_id)
        return jsonify(order=result)

    @app.get('/api/movements')
    @roles_allowed('administrador')
    def movements():
        rows = get_db().execute('''SELECT m.id,p.sku,p.name,m.delta,m.reason,u.username AS actor,
                                    m.order_id,m.created_at FROM inventory_movements m
                                    JOIN products p ON p.id=m.product_id
                                    JOIN users u ON u.id=m.actor_id
                                    ORDER BY m.id DESC LIMIT 500''').fetchall()
        return jsonify(movements=[dict(r) for r in rows])

    @app.get('/api/users')
    @roles_allowed('administrador')
    def users_list():
        rows = get_db().execute('SELECT id,username,role,created_at FROM users ORDER BY id').fetchall()
        return jsonify(users=[dict(r) for r in rows])

    @app.post('/api/users')
    @roles_allowed('administrador')
    def create_user():
        body = payload()
        username = required_string(body.get('username'), 'Usuario', 60)
        if not re.fullmatch(r'[a-zA-Z0-9_.-]+', username):
            raise ApiError('Usuario solo admite letras, números, puntos, guiones y guion bajo.')
        password = body.get('password')
        if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
            raise ApiError('La contraseña debe tener entre 8 y 128 caracteres.')
        role = body.get('role')
        if role not in ('administrador', 'bodega', 'ventas'):
            raise ApiError('Rol no válido.')
        with write_transaction() as db:
            cur = db.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',
                             (username, generate_password_hash(password), role))
        return jsonify(user=dict(id=cur.lastrowid, username=username, role=role)), 201

    @app.cli.command('create-admin')
    @click.argument('username')
    @click.password_option(confirmation_prompt=True)
    def create_admin_command(username, password):
        if not re.fullmatch(r'[a-zA-Z0-9_.-]{1,60}', username):
            raise click.ClickException('Usuario inválido.')
        if len(password) < 8:
            raise click.ClickException('La contraseña debe tener al menos 8 caracteres.')
        init_db()
        try:
            with write_transaction() as db:
                db.execute('INSERT INTO users(username,password_hash,role) VALUES(?,?,?)',
                           (username, generate_password_hash(password), 'administrador'))
        except sqlite3.IntegrityError as e:
            raise click.ClickException('El usuario ya existe.') from e
        click.echo(f'Administrador {username} creado correctamente.')

    @app.cli.command('seed-demo')
    def seed_demo_command():
        """Agrega datos ficticios para mostrar el proyecto en clase."""
        init_db()
        samples = [
            ('CAFE-001', 'Café de altura 250 g', 'Café', 450000, 18),
            ('CAFE-002', 'Café tostado 500 g', 'Café', 720000, 4),
            ('GOUR-001', 'Mermelada artesanal', 'Gourmet', 390000, 12),
            ('GOUR-002', 'Salsa de chile artesanal', 'Gourmet', 325000, 2),
            ('CARE-001', 'Jabón artesanal', 'Cuidado personal', 280000, 22),
            ('ART-001', 'Taza artesanal', 'Artesanías', 890000, 3),
        ]
        with write_transaction() as db:
            admin = db.execute("SELECT id FROM users WHERE role='administrador' ORDER BY id LIMIT 1").fetchone()
            if admin is None:
                raise click.ClickException('Primero creá un administrador con create-admin.')
            added = 0
            for sku, name, category, cents, qty in samples:
                if db.execute('SELECT id FROM products WHERE sku=?', (sku,)).fetchone():
                    continue
                cur = db.execute('INSERT INTO products(sku,name,category,price_cents,stock) VALUES(?,?,?,?,?)',
                                 (sku, name, category, cents, qty))
                db.execute('INSERT INTO inventory_movements(product_id,delta,reason,actor_id) VALUES(?,?,?,?)',
                           (cur.lastrowid, qty, 'Carga inicial de demostración', admin['id']))
                added += 1
        click.echo(f'Se agregaron {added} productos de demostración.')

    return app
