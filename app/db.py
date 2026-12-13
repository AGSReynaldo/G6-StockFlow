"""SQLite connection, schema initialization and explicit transaction helpers."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import click
from flask import current_app, g
from flask.cli import with_appcontext


def get_db():
    if 'db' not in g:
        conn = sqlite3.connect(current_app.config['DATABASE'], timeout=8, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON')
        conn.execute('PRAGMA busy_timeout = 8000')
        g.db = conn
    return g.db


def close_db(_error=None):
    conn = g.pop('db', None)
    if conn is not None:
        conn.close()


def init_db():
    db_path = Path(current_app.config['DATABASE'])
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db = get_db()
    # Read the schema from the package directory, never from untrusted input.
    script = Path(__file__).with_name('schema.sql').read_text(encoding='utf-8')
    db.executescript(script)


@contextmanager
def write_transaction():
    """Acquire an early write lock to serialize stock confirmations."""
    db = get_db()
    db.execute('BEGIN IMMEDIATE')
    try:
        yield db
    except BaseException:
        db.execute('ROLLBACK')
        raise
    else:
        db.execute('COMMIT')


@click.command('init-db')
@with_appcontext
def init_db_command():
    init_db()
    click.echo('Base de datos StockFlow creada.')


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
