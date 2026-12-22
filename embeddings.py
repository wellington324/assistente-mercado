import json
import math
import urllib.error
import urllib.request

_cache = {}


def gerar_embedding(texto: str) -> list[float] | None:
    if texto in _cache:
        return _cache[texto]

    url = "http://localhost:11434/api/embeddings"
    payload = {"model": "nomic-embed-text", "prompt": texto}
    dados = json.dumps(payload).encode("utf-8")
    requisicao = urllib.request.Request(
        url,
        data=dados,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=10) as resposta:
            corpo = resposta.read().decode("utf-8")
            objeto = json.loads(corpo)
            vetor = objeto.get("embedding")
            if not isinstance(vetor, list):
                return None
            _cache[texto] = vetor
            return vetor
    except Exception:
        return None


def similaridade_cosseno(a, b) -> float:
    if not a or not b:
        return 0.0
    if len(a) != len(b):
        return 0.0

    soma_produto = 0.0
    norma_a = 0.0
    norma_b = 0.0
    for x, y in zip(a, b):
        soma_produto += x * y
        norma_a += x * x
        norma_b += y * y

    norma_a = math.sqrt(norma_a)
    norma_b = math.sqrt(norma_b)
    if norma_a == 0.0 or norma_b == 0.0:
        return 0.0

    return soma_produto / (norma_a * norma_b)
