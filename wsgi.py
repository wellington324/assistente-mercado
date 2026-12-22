import os

from app import app, inicializar_banco
from waitress import serve

inicializar_banco()

if __name__ == "__main__":
    serve(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "5000")),
    )
