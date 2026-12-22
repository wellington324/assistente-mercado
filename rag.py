import re
import unicodedata

from embeddings import gerar_embedding, similaridade_cosseno


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return sem_acento.lower()


def _palavras(texto: str) -> set:
    normalizado = _normalizar(texto)
    return {
        palavra
        for palavra in re.findall(r"[a-z0-9]+", normalizado)
        if len(palavra) >= 3
    }


def carregar_trechos(caminho) -> list[dict]:
    with open(caminho, encoding="utf-8") as arquivo:
        conteudo = arquivo.read()

    trechos = []
    titulo_atual = None
    linhas_texto = []

    for linha in conteudo.splitlines():
        if linha.startswith("## "):
            if titulo_atual is not None:
                trechos.append(
                    {
                        "titulo": titulo_atual,
                        "texto": "\n".join(linhas_texto).strip(),
                    }
                )
            titulo_atual = linha[3:].strip()
            linhas_texto = []
        elif titulo_atual is not None:
            linhas_texto.append(linha)

    if titulo_atual is not None:
        trechos.append(
            {
                "titulo": titulo_atual,
                "texto": "\n".join(linhas_texto).strip(),
            }
        )

    return trechos


def buscar_trecho(pergunta, trechos) -> dict | None:
    palavras_pergunta = _palavras(pergunta)
    melhor = None
    melhor_pontuacao = 0

    for trecho in trechos:
        palavras_titulo = _palavras(trecho["titulo"])
        palavras_texto = _palavras(trecho["texto"])
        palavras_trecho = palavras_titulo | palavras_texto
        pontuacao = len(palavras_pergunta & palavras_trecho)

        if pontuacao > melhor_pontuacao:
            melhor_pontuacao = pontuacao
            melhor = trecho

    if melhor_pontuacao == 0:
        return None

    return melhor


def buscar_trecho_semantico(
    pergunta,
    trechos,
    gerar_embedding_func=None,
    limiar=0.45,
) -> dict | None:
    if gerar_embedding_func is None:
        gerar_embedding_func = gerar_embedding
    if not trechos:
        return None

    pergunta_embedding = gerar_embedding_func(pergunta)
    if pergunta_embedding is None:
        return None

    melhor = None
    melhor_score = 0.0

    for trecho in trechos:
        texto_trecho = (trecho.get("titulo", "") + " " + trecho.get("texto", "")).strip()
        trecho_embedding = gerar_embedding_func(texto_trecho)
        if trecho_embedding is None:
            continue

        score = similaridade_cosseno(pergunta_embedding, trecho_embedding)
        if score > melhor_score:
            melhor_score = score
            melhor = trecho

    if melhor is None or melhor_score < limiar:
        return None

    resultado = dict(melhor)
    resultado["score"] = melhor_score
    return resultado
