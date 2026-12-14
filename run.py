"""Punto de entrada para iniciar el servidor local de StockFlow."""
from app import create_app

app = create_app()

if __name__ == '__main__':
    app.run(debug=False, port=5000)
