# Assistente do Mercado (projeto fictício de estudo)

Este é um projeto **fictício de estudo de IA aplicada**. Não é um mercado real e não processa vendas reais. Serve para aprender, na prática, integração de terminal, banco de dados, API e um assistente com IA.

## Tecnologias e componentes

- Terminal em Python (`mercado.py`) com menu e operações básicas
- SQLite (`mercado.db`) com produtos, estoque e caixa
- Flask (`app.py`) com tela web e API JSON
- Assistente (`/api/perguntar`) com busca por produto/sinônimos, RAG com embeddings locais e busca semântica em `manual_mercado.md` e LLM local opcional via Ollama (`llama3.2:1b`)
- Agente (`agente.py`) com ferramentas de produto, manual, caixa e venda proposta
- Logs do agente (`logs_agente`) registrando perguntas e resultados
- Evals de comportamento (`tests/test_evals.py`) validando respostas do agente

## Como os dados e regras funcionam

- Preço e estoque vêm do SQLite.
- Regras de negócio e informações de atendimento vêm do `manual_mercado.md`.
- O LLM local é opcional: quando usado, ele apenas sugere um nome da lista existente; o preço e o estoque sempre vêm do banco. O LLM não inventa dados.

## Venda só com confirmação humana

O agente pode *propor* uma venda (`precisa_confirmacao: true` com `acao`), mas não a executa. A venda só acontece ao confirmar em `/api/agente/confirmar`.

## Como rodar

```bash
pip install -r requirements.txt
python app.py
```

Abra o navegador em: http://127.0.0.1:5000/

## Como testar

```bash
python -m pytest
```

Atualmente são 62 testes.

## Rotas principais

| Rota | Método | Descrição |
|------|--------|-----------|
| `/` | GET | Página inicial com produtos, caixa e formulários |
| `/api/produtos` | GET | Lista todos os produtos em JSON |
| `/api/produtos/<nome>` | GET | Busca um produto pelo nome em JSON |
| `/api/caixa` | GET | Retorna o valor atual do caixa em JSON |
| `/api/vender` | POST | Venda direta com nome e quantidade (baixa estoque e soma caixa) |
| `/api/perguntar` | POST | Assistente: produto/sinônimos, RAG e LLM local opcional |
| `/api/agente` | POST | Agente; pode propor venda sem executá-la |
| `/api/agente/confirmar` | POST | Executa uma venda proposta (com confirmação) |

## Estrutura de arquivos principais

- `app.py` — aplicação Flask, rotas web e API
- `agente.py` — lógica do agente (produto, manual, caixa, venda proposta)
- `rag.py` — carregamento e busca de trechos do manual (palavra-chave + embeddings semânticos)
- `embeddings.py` — geração de embeddings via Ollama e similaridade de cosseno
- `llm_client.py` — cliente opcional para o Ollama
- `templates/index.html` — interface web
- `static/style.css` — estilos
- `manual_mercado.md` — manual usado pelo RAG
- `mercado.db` — banco SQLite
- `mercado.py` — versão terminal
- `tests/` — testes automatizados

## Próximos passos

- Revisar o código linha por linha
- Implementar login/permissões e ambiente de produção
