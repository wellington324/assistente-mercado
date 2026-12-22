# Assistente do Mercado (projeto fictício de estudo)

Este é um projeto **fictício de estudo de IA aplicada**. Não é um mercado real e não processa vendas reais. Serve para aprender, na prática, integração de terminal, banco de dados, API e um assistente com IA.

## Demo online

Acesse a demo pública: https://assistente-mercado.onrender.com

Trata-se de uma demo pública de estudo com dados fictícios. No Render, o assistente usa fallback por palavra-chave porque o Ollama local não roda no servidor.

## Tecnologias e componentes

- Terminal em Python (`mercado.py`) com menu e operações básicas
- SQLite (`mercado.db`) com produtos, estoque e caixa
- Flask (`app.py`) com tela web e API JSON
- Assistente (`/api/perguntar`) com busca por produto/sinônimos, RAG com embeddings locais e busca semântica em `manual_mercado.md` e LLM local opcional via Ollama (`llama3.2:1b`)
- Agente (`agente.py`) com ferramentas de produto, manual, caixa e venda proposta
- Logs do agente (`logs_agente`) registrando perguntas e resultados
- Evals de comportamento (`tests/test_evals.py`) validando respostas do agente
- Dashboard web monocromático premium (preto/branco/cinza) com KPIs de caixa, produtos cadastrados, itens em estoque e estoque baixo; console do agente IA com confirmação humana; e filtros de produtos por nome e status (Todos / Estoque baixo / OK)
- Login e permissões (`/login`, `/logout`, sessão Flask) protegendo rotas de escrita

## Camada de segurança

- **Rate limit em memória por IP** (sem banco):
  - POST `/login`: no máximo 5 tentativas a cada 5 minutos; excedido retorna 429.
  - POST `/api/agente` e POST `/api/perguntar`: no máximo 30 pedidos por minuto; excedido retorna 429.
- **Cabeçalhos de segurança** em todas as respostas:
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: same-origin`
  - `Content-Security-Policy` compatível com CSS/JS inline do dashboard.
- **Cookies de sessão**: `HttpOnly`, `SameSite=Lax` e `Secure` controlado por `SESSION_COOKIE_SECURE`.
- **Modo produção (`APP_ENV=production`)**:
  - Exige `FLASK_SECRET_KEY`, `MERCADO_ADMIN_USER` e `MERCADO_ADMIN_PASSWORD_HASH` reais.
  - Não aceita fallback `admin`/`admin123`.
  - Falha na inicialização com erro claro se faltar configuração.

## Login com Google (OAuth — pronto para ativar)

O login com Google via OAuth (Authlib) está implementado e pronto para ativar, mas **não está ativado por padrão**:

- Só entra quem tiver o e-mail (em minúsculas) na lista `GOOGLE_ALLOWED_EMAILS`.
- O botão "Entrar com Google" fica oculto na tela de login quando não há configuração.
- A redirect URI cadastrada no Google Console deve ser exatamente: `https://assistente-mercado.onrender.com/auth/google/callback`
- Configure as variáveis `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_ALLOWED_EMAILS` e `GOOGLE_REDIRECT_URI` (opcional) para ativar.
- Sem essas variáveis, o login admin/senha continua funcionando normalmente.


## Como os dados e regras funcionam

- Preço e estoque vêm do SQLite.
- Regras de negócio e informações de atendimento vêm do `manual_mercado.md`.
- O LLM local é opcional: quando usado, ele apenas sugere um nome da lista existente; o preço e o estoque sempre vêm do banco. O LLM não inventa dados.

## Venda só com confirmação humana

O agente pode *propor* uma venda (`precisa_confirmacao: true` com `acao`), mas não a executa. A venda só acontece ao confirmar em `/api/agente/confirmar`.

## Login e permissões

O acesso às rotas que alteram dados exige login:

- Usuário admin vem das variáveis `MERCADO_ADMIN_USER` e `MERCADO_ADMIN_PASSWORD_HASH`.
- Para desenvolvimento local, fallback: usuário `admin`, senha `admin123` (armazenada como hash, nunca em texto puro).
- Rotas protegidas: POST `/vender`, `/cadastrar`, `/entrada`, `/fechar-caixa` (web) e POST `/api/vender`, `/api/agente/confirmar` (API).
- Consultas livres (sem login): GET `/`, `/api/produtos`, `/api/produtos/<nome>`, `/api/caixa`, POST `/api/perguntar`, POST `/api/agente`.

## Como rodar

```bash
pip install -r requirements.txt
python app.py
```

Abra o navegador em: http://127.0.0.1:5000/

### Produção (Windows)

Use o `wsgi.py` (que inicializa o banco e serve com Waitress) ou o Waitress direto sobre `app:app`:

```bash
pip install -r requirements.txt
python wsgi.py
```

> Note: `waitress-serve --host=127.0.0.1 --port=5000 app:app` não executa `inicializar_banco()`; use `python wsgi.py` para garantir a criação do banco.

Defina as variáveis de ambiente em `.env` (copie de `.env.example`) antes de rodar:

```powershell
$env:APP_ENV="production"
$env:FLASK_SECRET_KEY="sua-chave-secreta"
$env:MERCADO_ADMIN_USER="admin"
$env:MERCADO_ADMIN_PASSWORD_HASH="scrypt:..."
$env:SESSION_COOKIE_SECURE="1"
$env:HOST="127.0.0.1"
$env:PORT="5000"
$env:FLASK_DEBUG="0"
```

**AVISO:** nunca deixe o usuário e a senha padrão (`admin` / `admin123`) em produção. Troque `MERCADO_ADMIN_USER` e `MERCADO_ADMIN_PASSWORD_HASH` por valores reais e nunca armazene senhas em texto puro.

### Deploy no Render

1. Crie um serviço **Web** no Render apontando para este repositório.
2. Selecione o ambiente **Python** e o plano **Free**.
3. Configure:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python wsgi.py`
   - **Health Check Path:** `/health`
4. Adicione as variáveis de ambiente no painel do Render (ou use o `render.yaml`):
   - `APP_ENV=production`
   - `SESSION_COOKIE_SECURE=1`
   - `FLASK_DEBUG=0`
   - `FLASK_SECRET_KEY`, `MERCADO_ADMIN_USER` e `MERCADO_ADMIN_PASSWORD_HASH` como valores secos (`sync: false`, sem valores em texto claro).
5. O `wsgi.py` chama `inicializar_banco()` antes de servir com Waitress em `0.0.0.0:$PORT`, já que o Waitress importa `app:app` e não executa o bloco `__main__`.

**AVISO importante sobre SQLite:** o plano gratuito do Render usa disco temporário/efêmero. O banco SQLite (`mercado.db`) pode ser perdido/zerado em redeploy ou restart. Para persistência real, migre para um banco gerenciado (Postgres) e ajuste o `DB_PATH`/conexões. O `inicializar_banco()` é idempotente (só insere dados iniciais se a tabela `produtos` estiver vazia), então não duplica produtos, mas o conteúdo não persiste entre deploys no free.

**Ollama local não vai junto:** o modelo `llama3.2:1b` roda em localhost e não está disponível no ambiente Render. O assistente usa o fallback por palavra-chave (nomes de produtos, sinônimos e busca lexical no `manual_mercado.md`); o LLM local opcional simplesmente não responde — `perguntar_llm` retorna `None` e o fluxo segue pelo caminho de palavras-chave/RAG lexical.

## Como testar

```bash
python -m pytest
```

Atualmente são 85 testes.

## Rotas principais

| Rota | Método | Descrição |
|------|--------|-----------|
| `/` | GET | Página inicial com produtos, caixa e formulários |
| `/api/produtos` | GET | Lista todos os produtos em JSON |
| `/api/produtos/<nome>` | GET | Busca um produto pelo nome em JSON |
| `/api/caixa` | GET | Retorna o valor atual do caixa em JSON |
| `/health` | GET | Retorna `{"status": "ok"}` |
| `/api/vender` | POST | Venda direta com nome e quantidade (baixa estoque e soma caixa) |
| `/api/perguntar` | POST | Assistente: produto/sinônimos, RAG e LLM local opcional |
| `/api/agente` | POST | Agente; pode propor venda sem executá-la |
| `/api/agente/confirmar` | POST | Executa uma venda proposta (com confirmação) |
| `/login` | GET/POST | Formulário de login (usuário/senha) |
| `/logout` | GET | Encerra sessão do usuário |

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

- Login com Google restrito ao administrador
- Revisar o código linha por linha
- Persistência com banco gerenciado em uma versão futura
