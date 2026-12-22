import os
import sqlite3

import rag


def _conectar(db_path):
    conexao = sqlite3.connect(db_path)
    return conexao, conexao.cursor()


def consultar_produto(pergunta, db_path):
    texto = (pergunta or "").lower()
    sinônimos = {
        "feijoada": "feijão",
        "grão carioca": "feijão",
        "refri": "refrigerante",
    }
    alvo = None
    for sinonimo, produto in sinônimos.items():
        if sinonimo in texto:
            alvo = produto
            break
    if alvo is None:
        for nome in _nomes_produtos(db_path):
            if nome.lower() in texto:
                alvo = nome
                break

    if alvo is None:
        return None

    conexao, cursor = _conectar(db_path)
    try:
        cursor.execute(
            "SELECT nome, preco, quantidade FROM produtos WHERE nome = ?",
            (alvo,),
        )
        resultado = cursor.fetchone()
    finally:
        conexao.close()

    if resultado is None:
        return None

    nome, preco, quantidade = resultado
    preco_formatado = f"R$ {preco:.2f}".replace(".", ",")
    resposta = (
        f"Produto {nome}, preço {preco_formatado}, "
        f"quantidade em estoque: {quantidade}."
    )
    return {"resposta": resposta, "produto": nome, "preco": preco, "quantidade": quantidade}


def _nomes_produtos(db_path):
    conexao, cursor = _conectar(db_path)
    try:
        cursor.execute("SELECT nome FROM produtos")
        return [linha[0] for linha in cursor.fetchall()]
    except sqlite3.Error:
        return []
    finally:
        conexao.close()


def consultar_manual(pergunta, manual_path):
    if not os.path.exists(manual_path):
        return None
    try:
        trechos = rag.carregar_trechos(manual_path)
    except (OSError, UnicodeDecodeError):
        return None
    return rag.buscar_trecho(pergunta, trechos)


def consultar_caixa(db_path):
    conexao, cursor = _conectar(db_path)
    try:
        cursor.execute("SELECT valor FROM caixa WHERE id = 1")
        resultado = cursor.fetchone()
    except sqlite3.Error:
        return None
    finally:
        conexao.close()

    if resultado is None:
        return None

    valor = resultado[0]
    valor_formatado = f"R$ {valor:.2f}".replace(".", ",")
    return {"resposta": f"Caixa atual: {valor_formatado}.", "caixa": valor}


def _pergunta_sobre_caixa(pergunta):
    texto = (pergunta or "").lower()
    return "caixa" in texto or "saldo" in texto or "quanto vendeu" in texto


def responder_pergunta(pergunta, db_path, manual_path):
    if _pergunta_sobre_caixa(pergunta):
        caixa = consultar_caixa(db_path)
        if caixa is not None:
            return {
                "resposta": caixa["resposta"],
                "ferramenta": "caixa",
                "caixa": caixa["caixa"],
            }

    produto = consultar_produto(pergunta, db_path)
    if produto is not None:
        return {
            "resposta": produto["resposta"],
            "ferramenta": "produto",
            "produto": produto["produto"],
            "preco": produto["preco"],
            "quantidade": produto["quantidade"],
        }

    trecho = consultar_manual(pergunta, manual_path)
    if trecho is not None:
        return {
            "resposta": trecho["texto"],
            "ferramenta": "manual",
            "secao": trecho["titulo"],
        }

    return {
        "resposta": "Não encontrei esse produto no mercado.",
        "ferramenta": "nenhuma",
    }
