import os
import tempfile

import app
import rag

from app import app as flask_app


def fazer_login(client):
    client.post(
        "/login",
        data={"usuario": "admin", "senha": "admin123"},
        follow_redirects=True,
    )


def fazer_logout(client):
    client.get("/logout")


def setup_function(function):
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(tmp_fd)
    app.DB_PATH = tmp_path
    app.inicializar_banco()
    app.rate_limiter.reset()
    app.GOOGLE_CONFIGURED = False
    app.GOOGLE_ALLOWED_EMAILS = set()
    app.oauth = None
    function.tmp_path = tmp_path


def teardown_function(function):
    try:
        os.remove(function.tmp_path)
    except OSError:
        pass


def test_listar_produtos_retorna_lista_com_arroz():
    client = flask_app.test_client()
    resposta = client.get("/api/produtos")
    assert resposta.status_code == 200
    dados = resposta.get_json()
    nomes = [p["nome"] for p in dados]
    assert "arroz" in nomes


def test_caixa_retorna_zero_no_banco_novo():
    client = flask_app.test_client()
    resposta = client.get("/api/caixa")
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["caixa"] == 0


def test_health_retorna_status_ok():
    client = flask_app.test_client()
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"status": "ok"}


def test_perguntar_arroz_retorna_preco_e_estoque():
    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "qual o preço do arroz?"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert "arroz" in dados["resposta"].lower()
    assert "25,90" in dados["resposta"]
    assert dados["produto"] == "arroz"
    assert dados["preco"] == 25.90
    assert dados["quantidade"] == 25


def test_perguntar_pizza_retorna_404_nao_encontrado(monkeypatch):
    def fake_perguntar_llm(prompt):
        return "NENHUM"

    def embedding_none(_):
        return None

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)
    monkeypatch.setattr(rag, "gerar_embedding", embedding_none)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "qual o preço da pizza?"},
    )
    assert resposta.status_code == 404
    dados = resposta.get_json()
    assert dados["resposta"] == "Não encontrei esse produto no mercado."


def test_vender_leite_um_conferindo_total_e_caixa():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 1},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["mensagem"] == "Venda realizada."
    assert dados["produto"] == "leite"
    assert dados["quantidade"] == 1
    assert dados["total"] == 5.99
    assert dados["caixa"] == 5.99


def test_vender_quantidade_texto_retorna_400():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": "um"},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Quantidade inválida."


def test_vender_quantidade_zero_retorna_400():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 0},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Quantidade inválida."


def test_vender_nome_vazio_retorna_400():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/vender",
        json={"nome": "", "quantidade": 1},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Nome inválido."


def test_perguntar_pergunta_vazia_retorna_400():
    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": ""},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["resposta"] == "Digite uma pergunta."


def test_perguntar_llm_retorna_produto_valido(monkeypatch):
    def fake_perguntar_llm(prompt):
        return "feijão"

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "quero saber do grão carioca"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["produto"] == "feijão"
    assert dados["preco"] == 8.50
    assert dados["quantidade"] == 15


def test_perguntar_llm_retorna_nenhum(monkeypatch):
    def fake_perguntar_llm(prompt):
        return "NENHUM"

    def embedding_none(_):
        return None

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)
    monkeypatch.setattr(rag, "gerar_embedding", embedding_none)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "qual o preço da coisa que não existe?"},
    )
    assert resposta.status_code == 404
    assert resposta.get_json()["resposta"] == "Não encontrei esse produto no mercado."


def test_perguntar_llm_resposta_em_frase(monkeypatch):
    def fake_perguntar_llm(prompt):
        return "O produto é feijão."

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "quero saber do grão carioca"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["produto"] == "feijão"
    assert dados["preco"] == 8.50
    assert dados["quantidade"] == 15


def test_perguntar_feijoada_sem_llm(monkeypatch):
    chamado = []

    def fake_perguntar_llm(prompt):
        chamado.append(prompt)
        raise AssertionError("LLM não deveria ser chamado para sinônimo")

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "tem algo para fazer feijoada?"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["produto"] == "feijão"
    assert dados["preco"] == 8.50
    assert dados["quantidade"] == 15
    assert len(chamado) == 0


def test_perguntar_refri_sem_llm(monkeypatch):
    chamado = []

    def fake_perguntar_llm(prompt):
        chamado.append(prompt)
        raise AssertionError("LLM não deveria ser chamado para sinônimo")

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "quero um refri gelado"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["produto"] == "refrigerante"
    assert dados["preco"] == 6.50
    assert dados["quantidade"] == 24
    assert len(chamado) == 0


def test_perguntar_rag_horario(monkeypatch):
    def fake_perguntar_llm(prompt):
        raise AssertionError("LLM não deveria ser chamado para RAG")

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "qual horário domingo"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["secao"] == "Horário de funcionamento"
    assert "13h" in dados["resposta"]
    assert dados["fonte"] == "manual_mercado.md"


def test_perguntar_rag_troca(monkeypatch):
    def fake_perguntar_llm(prompt):
        raise AssertionError("LLM não deveria ser chamado para RAG")

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "posso trocar produto"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["secao"] == "Troca de produtos"
    assert "7 dias" in dados["resposta"]
    assert dados["fonte"] == "manual_mercado.md"


def test_agente_arroz_produto():
    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": "quanto custa o arroz"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["ferramenta"] == "produto"
    assert "arroz" in dados["resposta"].lower()


def test_agente_horario_manual(monkeypatch):
    def fake_perguntar_llm(prompt):
        raise AssertionError("LLM não deveria ser chamado para o agente")

    monkeypatch.setattr(app, "perguntar_llm", fake_perguntar_llm)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": "qual horário domingo"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["ferramenta"] == "manual"


def test_agente_caixa(tmp_path):
    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": "quanto tem no caixa"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["ferramenta"] == "caixa"


def test_agente_pergunta_vazia_retorna_400():
    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": ""},
    )
    assert resposta.status_code == 400


def test_agente_proposta_venda_leite(tmp_path):
    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": "vende 1 leite"},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["ferramenta"] == "venda"
    assert dados["precisa_confirmacao"] is True
    assert dados["acao"]["tipo"] == "vender"
    assert dados["acao"]["produto"] == "leite"
    assert dados["acao"]["quantidade"] == 1

    conexao = __import__("sqlite3").connect(app.DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT quantidade FROM produtos WHERE nome = 'leite'")
    assert cursor.fetchone()[0] == 15
    conexao.close()


def test_agente_confirmar_vende_leite():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/agente/confirmar",
        json={"acao": {"tipo": "vender", "produto": "leite", "quantidade": 2}},
    )
    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["produto"] == "leite"
    assert dados["quantidade"] == 2
    assert dados["total"] == 2 * 5.99

    conexao = __import__("sqlite3").connect(app.DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT quantidade FROM produtos WHERE nome = 'leite'")
    assert cursor.fetchone()[0] == 13
    cursor.execute("SELECT valor FROM caixa WHERE id = 1")
    assert cursor.fetchone()[0] == 2 * 5.99
    conexao.close()


def test_agente_confirmar_quantidade_invalida_retorna_400():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/agente/confirmar",
        json={"acao": {"tipo": "vender", "produto": "leite", "quantidade": 0}},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Quantidade inválida."


def test_agente_confirmar_produto_inexistente_retorna_404():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/agente/confirmar",
        json={"acao": {"tipo": "vender", "produto": "melancia", "quantidade": 1}},
    )
    assert resposta.status_code == 404
    assert resposta.get_json()["erro"] == "Produto não encontrado."


def _ultimos_logs():
    conexao = __import__("sqlite3").connect(app.DB_PATH)
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe "
        "FROM logs_agente ORDER BY id DESC LIMIT 1"
    )
    linha = cursor.fetchone()
    conexao.close()
    return linha


def test_log_pergunta_produto_sucesso():
    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": "quanto custa o arroz"},
    )
    assert resposta.status_code == 200
    pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe = _ultimos_logs()
    assert ferramenta == "produto"
    assert sucesso == 1
    assert precisa_confirmacao == 0


def test_log_pergunta_nenhuma(monkeypatch):
    def embedding_none(_):
        return None

    monkeypatch.setattr(rag, "gerar_embedding", embedding_none)

    client = flask_app.test_client()
    resposta = client.post(
        "/api/agente",
        json={"pergunta": "qual a velocidade da lua"},
    )
    assert resposta.status_code == 404
    pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe = _ultimos_logs()
    assert ferramenta == "nenhuma"
    assert sucesso == 0


def test_log_confirmacao_venda_sucesso():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/agente/confirmar",
        json={"acao": {"tipo": "vender", "produto": "leite", "quantidade": 1}},
    )
    assert resposta.status_code == 200
    pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe = _ultimos_logs()
    assert ferramenta == "venda"
    assert sucesso == 1


def test_log_confirmacao_invalida_sucesso_falso():
    client = flask_app.test_client()
    fazer_login(client)
    resposta = client.post(
        "/api/agente/confirmar",
        json={"acao": {"tipo": "vender", "produto": "leite", "quantidade": 0}},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Quantidade inválida."
    pergunta, ferramenta, precisa_confirmacao, sucesso, detalhe = _ultimos_logs()
    assert ferramenta == "venda"
    assert sucesso == 0


def test_api_vender_deslogado_retorna_401_e_nao_altera_banco():
    client = flask_app.test_client()
    antes = _qtd_produto("leite")
    resposta = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 1},
    )
    assert resposta.status_code == 401
    assert resposta.get_json()["erro"] == "Login necessário."
    depois = _qtd_produto("leite")
    assert antes == depois


def test_api_agente_confirmar_deslogado_retorna_401_e_nao_altera_banco():
    client = flask_app.test_client()
    antes = _qtd_produto("leite")
    resposta = client.post(
        "/api/agente/confirmar",
        json={"acao": {"tipo": "vender", "produto": "leite", "quantidade": 1}},
    )
    assert resposta.status_code == 401
    assert resposta.get_json()["erro"] == "Login necessário."
    depois = _qtd_produto("leite")
    assert antes == depois


def _qtd_produto(nome):
    conexao = __import__("sqlite3").connect(app.DB_PATH)
    cursor = conexao.cursor()
    cursor.execute("SELECT quantidade FROM produtos WHERE nome = ?", (nome,))
    valor = cursor.fetchone()[0]
    conexao.close()
    return valor


def test_login_errado_nao_autentica():
    client = flask_app.test_client()
    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "senha_errada"},
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    # Sem login, /api/vender deve continuar bloqueado
    resposta_venda = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 1},
    )
    assert resposta_venda.status_code == 401


def test_login_certo_autentica_e_permite_vender():
    client = flask_app.test_client()
    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "admin123"},
        follow_redirects=True,
    )
    assert resposta.status_code == 200

    resposta_venda = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 1},
    )
    assert resposta_venda.status_code == 200
    assert resposta_venda.get_json()["mensagem"] == "Venda realizada."


def test_logout_volta_a_bloquear_vender():
    client = flask_app.test_client()
    fazer_login(client)
    resposta_logout = client.get("/logout")
    assert resposta_logout.status_code == 302

    resposta_venda = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 1},
    )
    assert resposta_venda.status_code == 401


def test_consultas_livre_funcionam_deslogado():
    client = flask_app.test_client()

    resposta = client.get("/api/produtos")
    assert resposta.status_code == 200

    resposta = client.get("/api/produtos/arroz")
    assert resposta.status_code == 200

    resposta = client.get("/api/caixa")
    assert resposta.status_code == 200

    resposta = client.post(
        "/api/perguntar",
        json={"pergunta": "quanto custa o arroz"},
    )
    assert resposta.status_code == 200

    resposta = client.post(
        "/api/agente",
        json={"pergunta": "quanto custa o arroz"},
    )
    assert resposta.status_code == 200


def test_rate_limite_login_bloqueia_apos_5_tentativas():
    app.rate_limiter.reset()
    client = flask_app.test_client()

    for _ in range(5):
        resposta = client.post(
            "/login",
            data={"usuario": "admin", "senha": "errada"},
        )
        assert resposta.status_code in (200, 401)

    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "errada"},
    )
    assert resposta.status_code == 429
    assert resposta.get_json()["erro"]


def test_rate_limite_agente_bloqueia_apos_30_requisicoes():
    app.rate_limiter.reset()
    client = flask_app.test_client()

    for _ in range(30):
        resposta = client.post(
            "/api/agente",
            json={"pergunta": "quanto custa o arroz"},
        )
        assert resposta.status_code == 200

    resposta = client.post(
        "/api/agente",
        json={"pergunta": "quanto custa o arroz"},
    )
    assert resposta.status_code == 429
    assert resposta.get_json()["erro"]


def test_cabecalhos_seguracao_presentes():
    client = flask_app.test_client()
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.headers["X-Content-Type-Options"] == "nosniff"
    assert resposta.headers["X-Frame-Options"] == "DENY"
    assert resposta.headers["Referrer-Policy"] == "same-origin"
    assert "Content-Security-Policy" in resposta.headers


def test_health_continuar_livre_sem_rate_limit():
    app.rate_limiter.reset()
    client = flask_app.test_client()

    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"status": "ok"}


def test_cookies_sessao_httponly_samesite():
    client = flask_app.test_client()
    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "admin123"},
        follow_redirects=False,
    )
    set_cookie = resposta.headers.get("Set-Cookie", "")
    assert "session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie


def test_login_nao_mostra_botao_google_sem_configuracao():
    client = flask_app.test_client()
    resposta = client.get("/login")
    assert "Entrar com Google" not in resposta.get_data(as_text=True)


def test_login_mostra_botao_google_com_configuracao():
    app.GOOGLE_CONFIGURED = True
    client = flask_app.test_client()
    resposta = client.get("/login")
    assert "Entrar com Google" in resposta.get_data(as_text=True)


def test_login_google_sem_configuracao_volta_para_login():
    client = flask_app.test_client()
    resposta = client.get("/login/google", follow_redirects=False)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/login")


def _fake_google_oauth(email, email_verified=True, authorized=True):
    class FakeGoogle:
        def authorize_access_token(self):
            return {"userinfo": {"email": email, "email_verified": email_verified}}
        def userinfo(self):
            return {"email": email, "email_verified": email_verified}

    class FakeOAuth:
        google = FakeGoogle()

    return FakeOAuth()


def test_callback_google_email_permitido_cria_sessao():
    app.GOOGLE_CONFIGURED = True
    app.GOOGLE_ALLOWED_EMAILS = {"usuario@exemplo.com"}
    app.oauth = _fake_google_oauth("usuario@exemplo.com", email_verified=True)

    client = flask_app.test_client()
    resposta = client.get("/auth/google/callback", follow_redirects=False)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/")
    with client.session_transaction() as sess:
        assert sess["usuario"] == "usuario@exemplo.com"


def test_callback_google_email_fora_da_lista_nao_cria_sessao():
    app.GOOGLE_CONFIGURED = True
    app.GOOGLE_ALLOWED_EMAILS = {"autorizado@exemplo.com"}
    app.oauth = _fake_google_oauth("nao-autorizado@exemplo.com", email_verified=True)

    client = flask_app.test_client()
    resposta = client.get("/auth/google/callback", follow_redirects=False)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "usuario" not in sess


def test_callback_google_email_nao_verificado_nao_cria_sessao():
    app.GOOGLE_CONFIGURED = True
    app.GOOGLE_ALLOWED_EMAILS = {"usuario@exemplo.com"}
    app.oauth = _fake_google_oauth("usuario@exemplo.com", email_verified=False)

    client = flask_app.test_client()
    resposta = client.get("/auth/google/callback", follow_redirects=False)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "usuario" not in sess


def test_callback_google_excecao_authlib_nao_cria_sessao():
    app.GOOGLE_CONFIGURED = True
    app.GOOGLE_ALLOWED_EMAILS = {"usuario@exemplo.com"}

    class FakeGoogleEx:
        def authorize_access_token(self):
            raise Exception("Authlib error")

    class FakeOAuthEx:
        google = FakeGoogleEx()

    app.oauth = FakeOAuthEx()

    client = flask_app.test_client()
    resposta = client.get("/auth/google/callback", follow_redirects=False)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "usuario" not in sess


def test_next_externo_ignorado_login_atual():
    client = flask_app.test_client()
    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "admin123", "next": "//evil.com"},
        follow_redirects=False,
    )
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/")


def test_next_caminho_local_respeitado_login_atual():
    client = flask_app.test_client()
    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "admin123", "next": "/vender"},
        follow_redirects=False,
    )
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/vender")


def test_next_barra_invertida_ignorado_login_atual():
    client = flask_app.test_client()
    resposta = client.post(
        "/login",
        data={"usuario": "admin", "senha": "admin123", "next": "/\\evil.com"},
        follow_redirects=False,
    )
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/")


def test_callback_google_email_verified_false_string_nao_cria_sessao():
    app.GOOGLE_CONFIGURED = True
    app.GOOGLE_ALLOWED_EMAILS = {"usuario@exemplo.com"}
    app.oauth = _fake_google_oauth("usuario@exemplo.com", email_verified="false")

    client = flask_app.test_client()
    resposta = client.get("/auth/google/callback", follow_redirects=False)
    assert resposta.status_code == 302
    assert resposta.headers["Location"].endswith("/login")
    with client.session_transaction() as sess:
        assert "usuario" not in sess

