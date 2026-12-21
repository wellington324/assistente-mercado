import json
import urllib.request
import urllib.error


def perguntar_llm(prompt: str) -> str | None:
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": "llama3.2:1b",
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0,
            "num_predict": 120,
        },
    }
    dados = json.dumps(payload).encode("utf-8")
    requisicao = urllib.request.Request(
        url,
        data=dados,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=30) as resposta:
            corpo = resposta.read().decode("utf-8")
            objeto = json.loads(corpo)
            return objeto.get("response")
    except Exception:
        return None
