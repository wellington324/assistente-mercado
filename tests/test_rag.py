import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rag

CAMINHO_MANUAL = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "manual_mercado.md",
)


def test_carregar_trechos_encontra_horario():
    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    assert any(t["titulo"] == "Horário de funcionamento" for t in trechos)


def test_buscar_horario_domingo():
    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    resultado = rag.buscar_trecho("qual horário domingo", trechos)
    assert resultado is not None
    assert resultado["titulo"] == "Horário de funcionamento"


def test_buscar_troca_produto():
    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    resultado = rag.buscar_trecho("posso trocar produto", trechos)
    assert resultado is not None
    assert resultado["titulo"] == "Troca de produtos"


def test_buscar_sem_relacao():
    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    resultado = rag.buscar_trecho("qual o preço da melancia", trechos)
    assert resultado is None


def test_similaridade_cosseno_vetores_iguais():
    vetor = [1.0, 2.0, 3.0]
    score = rag.similaridade_cosseno(vetor, vetor)
    assert abs(score - 1.0) < 1e-9


def test_similaridade_cosseno_vetores_diferentes():
    score = rag.similaridade_cosseno([1.0, 0.0], [0.0, 1.0])
    assert score == 0.0


def test_similaridade_cosseno_vetores_opostos():
    score = rag.similaridade_cosseno([1.0, 0.0], [-1.0, 0.0])
    assert score < 0.0


def test_similaridade_cosseno_vetores_tamanhos_diferentes():
    score = rag.similaridade_cosseno([1.0, 0.0], [1.0, 0.0, 0.0])
    assert score == 0.0


def test_similaridade_cosseno_vetor_vazio():
    assert rag.similaridade_cosseno([], [1.0]) == 0.0
    assert rag.similaridade_cosseno([], []) == 0.0


def test_similaridade_cosseno_norma_zero():
    assert rag.similaridade_cosseno([0.0, 0.0], [1.0, 0.0]) == 0.0


def fake_embedding_texto(texto: str):
    """Retorna um vetor baseado na primeira palavra reconhecível."""
    texto = texto.lower()
    if "troc" in texto or "devolv" in texto:
        return [1.0, 0.0]
    if "hor" in texto:
        return [0.0, 1.0]
    if "caixa" in texto:
        return [0.0, 0.0, 1.0]
    return [0.0, 0.0]


def test_buscar_trecho_semantico_devolver_item():
    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    resultado = rag.buscar_trecho_semantico(
        "quero devolver um produto",
        trechos,
        gerar_embedding_func=fake_embedding_texto,
        limiar=0.0,
    )
    assert resultado is not None
    assert resultado["titulo"] == "Troca de produtos"


def test_buscar_trecho_semantico_embedding_none():
    def embedding_none(_):
        return None

    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    resultado = rag.buscar_trecho_semantico(
        "qualquer coisa",
        trechos,
        gerar_embedding_func=embedding_none,
        limiar=0.0,
    )
    assert resultado is None


def test_fallback_palavra_chave_sem_ollama():
    trechos = rag.carregar_trechos(CAMINHO_MANUAL)
    # Semantic with fake embedding that returns None → falls back to keyword
    resultado_semantico = rag.buscar_trecho_semantico(
        "qual o preço da melancia",
        trechos,
        gerar_embedding_func=lambda _: None,
        limiar=0.0,
    )
    assert resultado_semantico is None

    resultado_palavra = rag.buscar_trecho("qual o preço da melancia", trechos)
    assert resultado_palavra is None

    # Keyword fallback still finds real terms
    resultado_palavra = rag.buscar_trecho("horário domingo", trechos)
    assert resultado_palavra is not None
    assert resultado_palavra["titulo"] == "Horário de funcionamento"
