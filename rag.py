import re
import unicodedata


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
