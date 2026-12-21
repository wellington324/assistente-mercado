import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "mercado-web"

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


@app.route("/vender", methods=["POST"])
def vender():
    nome = request.form.get("nome")
    quantidade = int(request.form.get("quantidade", 0))

    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute("SELECT preco, quantidade FROM produtos WHERE nome = ?", (nome,))
    resultado = cursor.fetchone()

    if resultado is None:
        flash("Produto não encontrado.")
        conexao.close()
        return redirect(url_for("index"))

    preco, estoque = resultado

    if quantidade > estoque:
        flash("Estoque insuficiente.")
        conexao.close()
        return redirect(url_for("index"))

    cursor.execute(
        "UPDATE produtos SET quantidade = quantidade - ? WHERE nome = ?",
        (quantidade, nome),
    )

    cursor.execute("INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 0)")
    cursor.execute(
        "UPDATE caixa SET valor = valor + ? WHERE id = 1",
        (preco * quantidade,),
    )

    conexao.commit()
    conexao.close()

    flash("Venda realizada.")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
