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
