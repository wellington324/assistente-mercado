import os
import tempfile

import app

from app import app as flask_app


def setup_function(function):
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(tmp_fd)
    app.DB_PATH = tmp_path
    app.inicializar_banco()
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


def test_perguntar_pizza_retorna_404_nao_encontrado():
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
    resposta = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": "um"},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Quantidade inválida."


def test_vender_quantidade_zero_retorna_400():
    client = flask_app.test_client()
    resposta = client.post(
        "/api/vender",
        json={"nome": "leite", "quantidade": 0},
    )
    assert resposta.status_code == 400
    assert resposta.get_json()["erro"] == "Quantidade inválida."


def test_vender_nome_vazio_retorna_400():
    client = flask_app.test_client()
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
