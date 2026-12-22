import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import agente

PASTA_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANUAL_PATH = os.path.join(PASTA_PROJETO, "manual_mercado.md")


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
    produtos = [
        ("arroz", 25.90, 25),
        ("feijão", 8.50, 15),
        ("leite", 5.99, 15),
        ("refrigerante", 6.50, 24),
    ]
    cursor.executemany(
        "INSERT INTO produtos (nome, preco, quantidade) VALUES (?, ?, ?)",
        produtos,
    )
    conexao.commit()
    conexao.close()


def test_quanto_custa_arroz(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta("quanto custa o arroz", str(db_path), MANUAL_PATH)
    assert resultado["ferramenta"] == "produto"
    assert "arroz" in resultado["resposta"].lower()


def test_feijoada_retorna_feijao(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        "tem algo pra fazer feijoada", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "produto"
    assert resultado["produto"] == "feijão"


def test_horario_domingo_retorna_manual(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        "qual horário domingo", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "manual"
    assert "13h" in resultado["resposta"]


def test_quanto_tem_no_caixa(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        "quanto tem no caixa", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "caixa"
    assert resultado["caixa"] == 0


def test_pergunta_sem_relacao(tmp_path, monkeypatch):
    def embedding_none(_):
        return None

    monkeypatch.setattr(agente.rag, "gerar_embedding", embedding_none)

    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        "qual a velocidade da lua", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "nenhuma"


def _quantidade_leite(caminho):
    conexao = sqlite3.connect(caminho)
    cursor = conexao.cursor()
    cursor.execute("SELECT quantidade FROM produtos WHERE nome = 'leite'")
    valor = cursor.fetchone()[0]
    conexao.close()
    return valor


def test_vende_2_leites_propoe_e_nao_altera_banco(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    antes = _quantidade_leite(str(db_path))
    resultado = agente.responder_pergunta(
        "vende 2 leites", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "venda"
    assert resultado["precisa_confirmacao"] is True
    assert resultado["acao"]["tipo"] == "vender"
    assert resultado["acao"]["produto"] == "leite"
    assert resultado["acao"]["quantidade"] == 2
    assert resultado["total"] == 2 * 5.99
    assert _quantidade_leite(str(db_path)) == antes


def test_vende_feijao_propoe_um(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        "vende feijão", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "venda"
    assert resultado["precisa_confirmacao"] is True
    assert resultado["acao"]["produto"] == "feijão"
    assert resultado["acao"]["quantidade"] == 1


def test_vende_999_leites_estoque_insuficiente(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    antes = _quantidade_leite(str(db_path))
    resultado = agente.responder_pergunta(
        "vende 999 leites", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "venda"
    assert resultado["precisa_confirmacao"] is False
    assert "insuficiente" in resultado["resposta"].lower()
    assert _quantidade_leite(str(db_path)) == antes


def test_quanto_custa_leite_continua_produto(tmp_path):
    db_path = tmp_path / "mercado.db"
    preparar_banco(str(db_path))
    resultado = agente.responder_pergunta(
        "quanto custa o leite", str(db_path), MANUAL_PATH
    )
    assert resultado["ferramenta"] == "produto"
    assert resultado["precisa_confirmacao"] is False


def test_agente_semantico_devolver_item(monkeypatch):
    def fake_embedding(texto):
        texto = (texto or "").lower()
        if "troc" in texto or "devolv" in texto:
            return [1.0, 0.0]
        if "hor" in texto:
            return [0.0, 1.0]
        return [0.0, 0.0]

    monkeypatch.setattr(agente.rag, "gerar_embedding", fake_embedding)

    db_path = tmp_path_factory_gettmpdir() if False else None
    import tempfile

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    import os as _os

    _os.close(tmp_fd)
    try:
        preparar_banco(tmp_path)
        resultado = agente.responder_pergunta(
            "quero devolver um produto", tmp_path, MANUAL_PATH
        )
        assert resultado["ferramenta"] == "manual"
        assert "7 dias" in resultado["resposta"]
    finally:
        _os.remove(tmp_path)


def test_agente_ollama_desligado_fallback_palavra_chave(monkeypatch):
    def embedding_none(_):
        return None

    monkeypatch.setattr(agente.rag, "gerar_embedding", embedding_none)

    import tempfile
    import os as _os

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".db")
    _os.close(tmp_fd)
    try:
        preparar_banco(tmp_path)
        resultado = agente.responder_pergunta(
            "qual horário domingo", tmp_path, MANUAL_PATH
        )
        assert resultado["ferramenta"] == "manual"
        assert "13h" in resultado["resposta"]
    finally:
        _os.remove(tmp_path)
