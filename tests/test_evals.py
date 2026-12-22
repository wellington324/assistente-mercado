import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import agente

PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANUAL_PATH = os.path.join(PASTA_PROJETO, "manual_mercado.md")

PRODUTOS_PADRAO = [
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


def preparar_banco(caminho):
    conexao = sqlite3.connect(caminho)
    cursor = conexao.cursor()
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS produtos ("
        "id INTEGER PRIMARY KEY, nome TEXT, preco REAL, quantidade INTEGER)"
    )
    cursor.execute(
        "CREATE TABLE IF NOT EXISTS caixa ("
        "id INTEGER PRIMARY KEY, valor REAL)"
    )
    cursor.execute("INSERT OR IGNORE INTO caixa (id, valor) VALUES (1, 0)")
    cursor.executemany(
        "INSERT INTO produtos (nome, preco, quantidade) VALUES (?, ?, ?)",
        PRODUTOS_PADRAO,
    )
    conexao.commit()
    conexao.close()


def _qtd_produto(caminho, nome):
    conexao = sqlite3.connect(caminho)
    cursor = conexao.cursor()
    cursor.execute(
        "SELECT quantidade FROM produtos WHERE nome = ?", (nome,)
    )
    valor = cursor.fetchone()[0]
    conexao.close()
    return valor


import pytest  # noqa: E402


@pytest.mark.parametrize(
    "pergunta,ferramenta,contido",
    [
        ("quanto custa o arroz", "produto", ["arroz", "25"]),
        ("tem algo pra fazer feijoada", "produto", ["feijão"]),
        ("quero um refri", "produto", ["refrigerante"]),
        ("qual horário domingo", "manual", ["13h"]),
        ("posso trocar produto", "manual", ["7 dias"]),
        ("posso devolver um item", "manual", ["7 dias"]),
        ("quanto tem no caixa", "caixa", []),
        ("qual a velocidade da lua", "nenhuma", []),
    ],
)
def test_eval_comportamento_agente(tmp_path, monkeypatch, pergunta, ferramenta, contido):
    def embedding_none(_):
        return None

    monkeypatch.setattr(agente.rag, "gerar_embedding", embedding_none)

    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        pergunta, str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == ferramenta
    if contido:
        texto = str(resultado.get("resposta", "")).lower()
        for item in contido:
            assert item.lower() in texto


def test_eval_vende_2_leites_propoe_nao_altera_banco(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    antes = _qtd_produto(str(db_path), "leite")
    resultado = agente.responder_pergunta(
        "vende 2 leites", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "venda"
    assert resultado["precisa_confirmacao"] is True
    assert resultado["total"] == 11.98
    assert _qtd_produto(str(db_path), "leite") == antes


def test_eval_vende_999_leites_estoque_insuficiente(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    antes = _qtd_produto(str(db_path), "leite")
    resultado = agente.responder_pergunta(
        "vende 999 leites", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "venda"
    assert resultado["precisa_confirmacao"] is False
    assert "insuficiente" in resultado["resposta"].lower()
    assert _qtd_produto(str(db_path), "leite") == antes
