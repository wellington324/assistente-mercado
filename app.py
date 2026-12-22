import os
import sqlite3
import time
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from werkzeug.security import check_password_hash

from llm_client import perguntar_llm
from rag import carregar_trechos, buscar_trecho, buscar_trecho_semantico
from agente import responder_pergunta

app = Flask(__name__)

APP_ENV = os.environ.get("APP_ENV", "development")

_secret_key = os.environ.get("FLASK_SECRET_KEY")
_admin_user = os.environ.get("MERCADO_ADMIN_USER")
_admin_hash = os.environ.get("MERCADO_ADMIN_PASSWORD_HASH")

if APP_ENV == "production":
    if not _secret_key:
        raise RuntimeError("FLASK_SECRET_KEY é obrigatório quando APP_ENV=production")
    if not _admin_user:
        raise RuntimeError("MERCADO_ADMIN_USER é obrigatório quando APP_ENV=production")
    if not _admin_hash:
        raise RuntimeError("MERCADO_ADMIN_PASSWORD_HASH é obrigatório quando APP_ENV=production")
    app.secret_key = _secret_key
    ADMIN_USER = _admin_user
    ADMIN_PASSWORD_HASH = _admin_hash
else:
    app.secret_key = _secret_key or "dev-local-only"
    ADMIN_USER = _admin_user or "admin"
    ADMIN_PASSWORD_HASH = _admin_hash or (
        "scrypt:32768:8:1$KQAbsuFExZiTe4E6$beca6beab0c65da2037600431c0bddf77ad7dcc322a5cae1ef61a1c8896adc5205ddb3226cfebc5b3ca1f999d4f49db81ad9537490733361c43ec484d052ed78"
    )

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"


class RateLimiter:
    def __init__(self, clock=None):
        self.clock = clock or time.time
        self._buckets = {}

    def is_allowed(self, key, max_requests, window_seconds):
        now = self.clock()
        cutoff = now - window_seconds
        timestamps = [t for t in self._buckets.get(key, []) if t > cutoff]
        if len(timestamps) >= max_requests:
            self._buckets[key] = timestamps
            return False
        timestamps.append(now)
        self._buckets[key] = timestamps
        return True

    def reset(self):
        self._buckets = {}


rate_limiter = RateLimiter()

CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "base-uri 'self';"
)


@app.after_request
def _security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = CSP
    return response


@app.before_request
def _rate_limit():
    ip = request.remote_addr or "unknown"
    path = request.path
    method = request.method

    if path == "/login" and method == "POST":
        if not rate_limiter.is_allowed(f"login:{ip}", 5, 300):
            return (
                jsonify({"erro": "Muitas tentativas de login. Tente novamente em 5 minutos."}),
                429,
            )

    if path in ("/api/agente", "/api/perguntar") and method == "POST":
        if not rate_limiter.is_allowed(f"api:{ip}", 30, 60):
            return (
                jsonify({"erro": "Muitas requisições. Tente novamente em 1 minuto."}),
                429,
            )


def login_required(view):
    def wrapper(*args, **kwargs):
        if not session.get("usuario"):
            if request.path.startswith("/api/"):
                return jsonify({"erro": "Login necessário."}), 401
            flash("Faça login para continuar.")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    wrapper.__name__ = view.__name__
    return wrapper


DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "mercado.db"
)

MANUAL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "manual_mercado.md"
)


def ler_produtos():
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT nome, preco, quantidade FROM produtos")
    produtos = cursor.fetchall()
    conexao.close()
    return produtos


def ler_caixa():
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS caixa (id INTEGER PRIMARY KEY, valor REAL)")
    cursor.execute("INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 0)")
    conexao.commit()
    cursor.execute("SELECT valor FROM caixa WHERE id = 1")
    valor = cursor.fetchone()[0]
    conexao.close()
    return valor


@app.route("/")
def index():
    produtos = ler_produtos()
    caixa = ler_caixa()
    total_produtos = len(produtos)
    total_itens_estoque = sum(produto[2] for produto in produtos)
    produtos_estoque_baixo = sum(1 for produto in produtos if produto[2] <= 10)
    return render_template(
        "index.html",
        produtos=produtos,
        caixa=caixa,
        usuario=session.get("usuario"),
        total_produtos=total_produtos,
        total_itens_estoque=total_itens_estoque,
        produtos_estoque_baixo=produtos_estoque_baixo,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form.get("usuario", "")
        senha = request.form.get("senha", "")
        if usuario == ADMIN_USER and check_password_hash(ADMIN_PASSWORD_HASH, senha):
            session["usuario"] = usuario
            next_url = request.form.get("next") or request.args.get("next") or url_for("index")
            return redirect(next_url)
        flash("Usuário ou senha inválidos.")
    return render_template("login.html", next=request.args.get("next", ""))


@app.route("/logout")
def logout():
    session.pop("usuario", None)
    flash("Você saiu.")
    return redirect(url_for("index"))


@app.route("/vender", methods=["POST"])
@login_required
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


@app.route("/cadastrar", methods=["POST"])
@login_required
def cadastrar():
    nome = request.form.get("nome")
    preco = float(request.form.get("preco", 0))
    quantidade = int(request.form.get("quantidade", 0))

    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute("SELECT id FROM produtos WHERE nome = ?", (nome,))
    if cursor.fetchone() is not None:
        flash("Produto já cadastrado.")
        conexao.close()
        return redirect(url_for("index"))

    cursor.execute(
        "INSERT INTO produtos (nome, preco, quantidade) VALUES (?, ?, ?)",
        (nome, preco, quantidade),
    )
    conexao.commit()
    conexao.close()

    flash("Produto cadastrado.")
    return redirect(url_for("index"))


@app.route("/entrada", methods=["POST"])
@login_required
def entrada():
    nome = request.form.get("nome")
    quantidade = int(request.form.get("quantidade", 0))

    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute(
        "UPDATE produtos SET quantidade = quantidade + ? WHERE nome = ?",
        (quantidade, nome),
    )

    if cursor.rowcount == 0:
        flash("Produto não encontrado.")
        conexao.close()
        return redirect(url_for("index"))

    conexao.commit()
    conexao.close()

    flash("Estoque atualizado.")
    return redirect(url_for("index"))


@app.route("/fechar-caixa", methods=["POST"])
@login_required
def fechar_caixa():
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute(
        "INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 0)"
    )
    cursor.execute(
        "UPDATE caixa SET valor = 0 WHERE id = 1"
    )

    conexao.commit()
    conexao.close()

    flash("Caixa fechado.")
    return redirect(url_for("index"))


@app.route("/api/produtos", methods=["GET"])
def api_produtos():
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT nome, preco, quantidade FROM produtos")
    produtos = []
    for nome, preco, quantidade in cursor.fetchall():
        produtos.append({"nome": nome, "preco": preco, "quantidade": quantidade})
    conexao.close()
    return jsonify(produtos)


@app.route("/api/produtos/<nome>", methods=["GET"])
def api_produto_por_nome(nome):
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT nome, preco, quantidade FROM produtos WHERE nome = ?",
        (nome,),
    )
    resultado = cursor.fetchone()
    conexao.close()
    if resultado is None:
        return jsonify({"erro": "Produto não encontrado."}), 404
    n, preco, quantidade = resultado
    return jsonify({"nome": n, "preco": preco, "quantidade": quantidade})


@app.route("/api/vender", methods=["POST"])
def api_vender():
    if not session.get("usuario"):
        return jsonify({"erro": "Login necessário."}), 401

    dados = request.get_json(silent=True) or {}
    nome = dados.get("nome")
    quantidade = dados.get("quantidade")

    if not nome or not str(nome).strip():
        return jsonify({"erro": "Nome inválido."}), 400

    if (
        not isinstance(quantidade, int)
        or isinstance(quantidade, bool)
        or quantidade <= 0
    ):
        return jsonify({"erro": "Quantidade inválida."}), 400

    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute(
        "SELECT preco, quantidade FROM produtos WHERE nome = ?",
        (nome,),
    )
    resultado = cursor.fetchone()

    if resultado is None:
        conexao.close()
        return jsonify({"erro": "Produto não encontrado."}), 404

    preco, estoque = resultado

    if quantidade > estoque:
        conexao.close()
        return jsonify({"erro": "Estoque insuficiente."}), 400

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

    cursor.execute("SELECT valor FROM caixa WHERE id = 1")
    caixa_atualizado = cursor.fetchone()[0]
    conexao.close()

    total = preco * quantidade
    return jsonify(
        {
            "mensagem": "Venda realizada.",
            "produto": nome,
            "quantidade": quantidade,
            "total": total,
            "caixa": caixa_atualizado,
        }
    )


@app.route("/api/perguntar", methods=["POST"])
def api_perguntar():
    dados = request.get_json(silent=True) or {}
    pergunta = dados.get("pergunta", "")

    if not pergunta or not str(pergunta).strip():
        return jsonify({"resposta": "Digite uma pergunta."}), 400

    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT nome, preco, quantidade FROM produtos")
    produtos = cursor.fetchall()
    conexao.close()

    pergunta_lower = pergunta.lower()
    for nome, preco, quantidade in produtos:
        if nome.lower() in pergunta_lower:
            preco_formatado = f"R$ {preco:.2f}".replace(".", ",")
            resposta = (
                f"Produto {nome}, preço {preco_formatado}, "
                f"quantidade em estoque: {quantidade}."
            )
            return jsonify(
                {
                    "resposta": resposta,
                    "produto": nome,
                    "preco": preco,
                    "quantidade": quantidade,
                }
            )

    nomes = [nome for nome, _, _ in produtos]

    sinônimos = {
        "feijoada": "feijão",
        "grão carioca": "feijão",
        "bebida de lata": "refrigerante",
        "refri": "refrigerante",
    }
    for sinonimo, alvo in sinônimos.items():
        if sinonimo in pergunta_lower:
            for n, preco, quantidade in produtos:
                if n.lower() == alvo.lower():
                    preco_formatado = f"R$ {preco:.2f}".replace(".", ",")
                    resposta = (
                        f"Produto {n}, preço {preco_formatado}, "
                        f"quantidade em estoque: {quantidade}."
                    )
                    return jsonify(
                        {
                            "resposta": resposta,
                            "produto": n,
                            "preco": preco,
                            "quantidade": quantidade,
                        }
                    )

    trechos = []
    if os.path.exists(MANUAL_PATH):
        try:
            trechos = carregar_trechos(MANUAL_PATH)
        except (OSError, UnicodeDecodeError):
            trechos = []

    trecho = buscar_trecho_semantico(pergunta, trechos)
    if trecho is None:
        trecho = buscar_trecho(pergunta, trechos)
    if trecho is not None:
        return jsonify(
            {
                "resposta": trecho["texto"],
                "fonte": "manual_mercado.md",
                "secao": trecho["titulo"],
            }
        )

    nomes_listagem = "\n".join(f"- {nome}" for nome in nomes)
    prompt = (
        "Lista de produtos disponíveis no mercado:\n"
        f"{nomes_listagem}\n\n"
        "Exemplos:\n"
        "Pergunta: quero saber do grão carioca -> feijão\n"
        "Pergunta: tem algo para fazer feijoada? -> feijão\n"
        "Pergunta: quero uma bebida de lata gelada -> refrigerante\n"
        "Pergunta: qual o preço da pizza? -> NENHUM\n\n"
        f"Pergunta do usuário: {pergunta}\n\n"
        "Responda somente com um nome exato da lista acima, "
        "ou a palavra NENHUM."
    )

    resposta_llm = perguntar_llm(prompt)
    if resposta_llm:
        texto = resposta_llm.strip()
        encontrados = []
        for nome in nomes:
            if nome.lower() in texto.lower():
                encontrados.append(nome)
        if len(encontrados) == 1:
            nome = encontrados[0]
            for n, preco, quantidade in produtos:
                if n.lower() == nome.lower():
                    preco_formatado = f"R$ {preco:.2f}".replace(".", ",")
                    resposta = (
                        f"Produto {n}, preço {preco_formatado}, "
                        f"quantidade em estoque: {quantidade}."
                    )
                    return jsonify(
                        {
                            "resposta": resposta,
                            "produto": n,
                            "preco": preco,
                            "quantidade": quantidade,
                        }
                    )

    return jsonify(
        {"resposta": "Não encontrei esse produto no mercado."}
    ), 404


@app.route("/api/agente", methods=["POST"])
def api_agente():
    dados = request.get_json(silent=True) or {}
    pergunta = dados.get("pergunta", "")

    if not pergunta or not str(pergunta).strip():
        return jsonify({"resposta": "Digite uma pergunta."}), 400

    resultado = responder_pergunta(pergunta, DB_PATH, MANUAL_PATH)
    ferramenta = resultado.get("ferramenta")
    precisa_confirmacao = resultado.get("precisa_confirmacao", False)
    acao = resultado.get("acao")
    detalhe = "proposta" if acao else "consulta"

    if ferramenta == "nenhuma":
        registrar_log_agente(pergunta, ferramenta, precisa_confirmacao, False, "sem resultado")
        return jsonify(
            {
                "resposta": resultado.get("resposta"),
                "ferramenta": ferramenta,
                "precisa_confirmacao": precisa_confirmacao,
            }
        ), 404

    registrar_log_agente(pergunta, ferramenta, precisa_confirmacao, True, detalhe)
    return jsonify(
        {
            "resposta": resultado.get("resposta"),
            "ferramenta": ferramenta,
            "precisa_confirmacao": precisa_confirmacao,
            "acao": acao,
        }
    )


@app.route("/api/agente/confirmar", methods=["POST"])
def api_agente_confirmar():
    if not session.get("usuario"):
        return jsonify({"erro": "Login necessário."}), 401

    dados = request.get_json(silent=True) or {}
    acao = dados.get("acao") or {}

    if acao.get("tipo") != "vender":
        registrar_log_agente("confirmar venda", "venda", False, False, "tipo invalido")
        return jsonify({"erro": "Ação inválida."}), 400

    produto = acao.get("produto")
    quantidade = acao.get("quantidade")

    if not produto or not str(produto).strip():
        registrar_log_agente("confirmar venda", "venda", False, False, "produto invalido")
        return jsonify({"erro": "Produto inválido."}), 400

    if (
        not isinstance(quantidade, int)
        or isinstance(quantidade, bool)
        or quantidade <= 0
    ):
        registrar_log_agente("confirmar venda", "venda", False, False, "quantidade invalida")
        return jsonify({"erro": "Quantidade inválida."}), 400

    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute(
        "SELECT preco, quantidade FROM produtos WHERE nome = ?",
        (produto,),
    )
    resultado = cursor.fetchone()

    if resultado is None:
        conexao.close()
        registrar_log_agente("confirmar venda", "venda", False, False, "produto nao encontrado")
        return jsonify({"erro": "Produto não encontrado."}), 404

    preco, estoque = resultado

    if quantidade > estoque:
        conexao.close()
        registrar_log_agente("confirmar venda", "venda", False, False, "estoque insuficiente")
        return jsonify({"erro": "Estoque insuficiente."}), 400

    cursor.execute(
        "UPDATE produtos SET quantidade = quantidade - ? WHERE nome = ?",
        (quantidade, produto),
    )

    cursor.execute("INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 0)")
    cursor.execute(
        "UPDATE caixa SET valor = valor + ? WHERE id = 1",
        (preco * quantidade,),
    )
    conexao.commit()

    cursor.execute("SELECT valor FROM caixa WHERE id = 1")
    caixa_atualizado = cursor.fetchone()[0]
    conexao.close()

    total = preco * quantidade
    registrar_log_agente("confirmar venda", "venda", False, True, "venda executada")
    return jsonify(
        {
            "resposta": "Venda realizada.",
            "produto": produto,
            "quantidade": quantidade,
            "total": total,
            "caixa": caixa_atualizado,
        }
    )


@app.route("/api/caixa", methods=["GET"])
def api_caixa():
    return jsonify({"caixa": ler_caixa()})


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


def registrar_log_agente(pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe):
    try:
        conexao = sqlite3.connect(DB_PATH)
        cursor = conexao.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS logs_agente ("
            "id INTEGER PRIMARY KEY, "
            "criado_em TEXT, "
            "pergunta TEXT, "
            "ferramenta TEXT, "
            "precisa_confirmacao INTEGER, "
            "sucesso INTEGER, "
            "detalhe TEXT)"
        )
        cursor.execute(
            "INSERT INTO logs_agente "
            "(criado_em, pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe) "
            "VALUES (datetime('now'), ?, ?, ?, ?, ?)",
            (pergunta, ferramenta, int(bool(precisa_confirmacao)), int(bool(sucesso)), detalhe),
        )
        conexao.commit()
        conexao.close()
    except sqlite3.Error:
        pass


def inicializar_banco():
    conexao = sqlite3.connect(DB_PATH)
    cursor = conexao.cursor()

    cursor.execute(
        "CREATE TABLE IF NOT EXISTS produtos ("
        "id INTEGER PRIMARY KEY, "
        "nome TEXT, "
        "preco REAL, "
        "quantidade INTEGER)"
    )
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS caixa ("
        "id INTEGER PRIMARY KEY, "
        "valor REAL)"
    )
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS logs_agente ("
        "id INTEGER PRIMARY KEY, "
        "criado_em TEXT, "
        "pergunta TEXT, "
        "ferramenta TEXT, "
        "precisa_confirmacao INTEGER, "
        "sucesso INTEGER, "
        "detalhe TEXT)"
    )
    cursor.execute(
        "INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 0)"
    )

    cursor.execute("SELECT COUNT(*) FROM produtos")
    if cursor.fetchone()[0] == 0:
        produtos_iniciais = [
            ("arroz", 25.90, 25),
            ("feijão", 8.50, 15),
            ("leite", 5.99, 15),
            ("macarrão", 4.50, 30),
            ("açúcar", 3.99, 25),
            ("sal", 2.50, 40),
            ("óleo", 7.99, 15),
            ("café", 12.99, 10),
            ("chá", 6.50, 20),
            ("biscoito", 4.99, 30),
            ("refrigerante", 6.50, 24),
        ]
        cursor.executemany(
            "INSERT INTO produtos (nome, preco, quantidade) VALUES (?, ?, ?)",
            produtos_iniciais,
        )

    conexao.commit()
    conexao.close()


if __name__ == "__main__":
    inicializar_banco()
    host = os.environ.get("HOST", "127.0.0.1")
    porta = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host=host, port=porta, debug=debug)
