import os
import sqlite3
from flask import Flask, render_template

app = Flask(__name__)

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "mercado.db"
)


def ler_produtos():
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT nome, preco, quantidade FROM produtos")
    produtos = cursor.fetchall()
    conexao.close()
    return produtos


@app.route("/")
def index():
    produtos = ler_produtos()
    return render_template("index.html", produtos=produtos)


if __name__ == "__main__":
    app.run(debug=True)
