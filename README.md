# Assistente do Mercado

Sistema de mercado fictício de estudo em Python, com menu no terminal, banco de dados SQLite, tela web Flask, API JSON e assistente básico que responde preço e estoque consultando o banco sem inventar dados.

## O que já funciona

- Menu interativo no terminal (`mercado.py`)
- Ver produtos, vender com baixa de estoque e validações
- Ver caixa do dia, cadastrar produto, entrada de estoque, fechar caixa
- Produtos, estoque e caixa salvos em SQLite
- Tela web Flask com formulários de venda, cadastro, entrada de estoque e fechamento de caixa
- API JSON com rotas para produtos, caixa, venda e assistente
- Assistente básico que busca produto pelo nome dentro da pergunta e responde preço e estoque do banco

## Tecnologias

- Python
- SQLite
- Flask (web e API)

## Como rodar

```bash
pip install -r requirements.txt
python app.py
```

Abra o navegador em: http://127.0.0.1:5000/

## Rotas principais

| Rota | Método | Descrição |
|------|--------|-----------|
| `/` | GET | Página inicial com produtos, caixa e formulários |
| `/api/produtos` | GET | Lista todos os produtos em JSON |
| `/api/produtos/<nome>` | GET | Busca um produto pelo nome em JSON |
| `/api/caixa` | GET | Retorna o valor atual do caixa em JSON |
| `/api/vender` | POST | Recebe JSON com nome e quantidade, baixa estoque e atualiza caixa |
| `/api/perguntar` | POST | Recebe JSON com pergunta e responde preço e estoque do produto encontrado |

## O que não está pronto

Não há LLM, RAG ou agente implementado. O assistente atual apenas faz busca textual simples no banco de dados SQLite.

## Próximos passos

- Adicionar LLM/RAG para o assistente entender perguntas livremente
- Implementar agente de mercado com mais regras de negócio
- Testes automatizados e ambiente de produção
