"""Validación independiente del esquema SQLite; no requiere Flask."""
from pathlib import Path
import sqlite3

SCHEMA = Path(__file__).resolve().parents[1] / 'app' / 'schema.sql'


def main():
    conn = sqlite3.connect(':memory:')
    conn.executescript(SCHEMA.read_text(encoding='utf-8'))
    assert conn.execute('PRAGMA foreign_keys').fetchone()[0] == 1
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {'users', 'products', 'orders', 'order_items', 'inventory_movements', 'order_events'} <= tables
    conn.execute("INSERT INTO users(username, password_hash, role) VALUES('admin', 'hash', 'administrador')")
    conn.execute("INSERT INTO products(sku, name, price_cents, stock) VALUES('SKU-01','Prueba',100,2)")
    for sql in [
        "INSERT INTO products(sku,name,price_cents,stock) VALUES('sku-01','Duplicado',100,2)",
        "UPDATE products SET stock=-1 WHERE sku='SKU-01'",
        "INSERT INTO products(sku,name,price_cents,stock) VALUES('SKU-02','Precio inválido',-1,0)",
    ]:
        try:
            conn.execute(sql)
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError('Regla SQL no respetada: ' + sql)
    stock = conn.execute("SELECT stock FROM products WHERE sku='SKU-01'").fetchone()[0]
    assert stock == 2
    print('OK: esquema SQLite, claves foráneas, SKU único, precio y stock no negativos.')


if __name__ == '__main__':
    main()
