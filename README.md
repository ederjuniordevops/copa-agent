# ⚽ Copa Agent v2 — Previsão Inteligente com Contexto

Agente de IA para previsão de resultados da Copa do Mundo, usando modelo estatístico **Poisson/Dixon-Coles** combinado com contexto em tempo real (escalações, lesões, suspensões).

> Evolução do projeto original do curso, com atualização automática de dados e análise contextual pré-jogo.

---

## O que foi adicionado nesta versão

| | v1 (original) | v2 (este repositório) |
|---|---|---|
| Modelo estatístico | ✅ Poisson/Dixon-Coles | ✅ mesmo modelo |
| Atualização de dados | ❌ manual (`treinar.py`) | ✅ automática via tool |
| Escalação / lesões | ❌ não considera | ✅ `buscar_contexto()` |
| Deploy | ❌ só local | ✅ Railway com 1 clique |
| Aviso de desatualização | ❌ | ✅ alerta automático |

---

## Arquitetura

```
usuário
   │
   ▼
copa_agent (Gemini 2.0 Flash via Google ADK)
   │
   ├── buscar_contexto()     ← lesões, suspensões, forma recente
   ├── prever_resultado()    ← modelo Poisson/Dixon-Coles
   ├── atualizar_dados()     ← baixa resultados + retreina
   └── listar_selecoes()     ← helper de nomes
          │
          ▼
      FastAPI (api.py)
          │
          ├── /prever
          ├── /atualizar   ← NOVO
          ├── /times
          └── /health
```

---

## Instalação local

```bash
# 1. Clone e entre no projeto
git clone https://github.com/seu-usuario/copa-agent.git
cd copa-agent

# 2. Crie o ambiente virtual
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Configure as variáveis de ambiente
cp .env.example .env
# edite .env com suas chaves

# 5. Treine o modelo inicial
python treinar.py

# 6. Suba a API
uvicorn api:app --reload --port 8000

# 7. Em outro terminal, suba o agente
adk web
```

---

## Chaves necessárias

| Variável | Onde obter | Obrigatório? |
|---|---|---|
| `GOOGLE_API_KEY` | [aistudio.google.com](https://aistudio.google.com) | ✅ Sim |
| `API_FOOTBALL_KEY` | [rapidapi.com/api-sports](https://rapidapi.com/api-sports/api/api-football) | ⚡ Opcional |

> Sem `API_FOOTBALL_KEY`, a tool `buscar_contexto()` usa o conhecimento interno do Gemini sobre escalações — funciona, mas pode estar desatualizado. Com a chave (plano free: 100 req/dia), os dados são em tempo real.

---

## Como o agente raciocina

Ao receber "quem ganha França x Brasil?", o agente:

1. Chama `buscar_contexto("France", "Brazil")` — verifica lesões e forma recente
2. Chama `prever_resultado("France", "Brazil")` — obtém probabilidades estatísticas
3. Integra os dois: *"O modelo diz 48% Brasil, mas Vinicius Jr. está suspenso — considere reduzir para ~40%"*
4. Se o modelo estiver desatualizado, sugere rodar `atualizar_dados()`

---

## Atualização automática dos dados

O modelo é treinado com dados históricos de jogos internacionais do dataset [`martj42/international_results`](https://github.com/martj42/international_results), atualizado semanalmente.

Para atualizar via agente, basta pedir: *"atualize os dados"*

Ou via API:
```bash
curl -X POST http://localhost:8000/atualizar
```

---

## Deploy no Railway

[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/new/template)

1. Faça fork deste repositório
2. Acesse [railway.app](https://railway.app) e conecte seu GitHub
3. Selecione este repositório — o `railway.toml` configura tudo automaticamente
4. Adicione as variáveis de ambiente no painel do Railway
5. Pronto — a API estará em `https://seu-projeto.railway.app`

---

## Endpoints da API

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Status do modelo |
| GET | `/times?busca=bra` | Lista seleções disponíveis |
| GET | `/prever?casa=Brazil&fora=France` | Probabilidades do confronto |
| POST | `/atualizar` | Baixa dados novos e retreina |

Documentação interativa: `http://localhost:8000/docs`

---

## Tecnologias

- **Google ADK** — framework do agente
- **Gemini 2.0 Flash** — LLM do agente
- **FastAPI** — API REST
- **Poisson/Dixon-Coles** — modelo estatístico de previsão
- **API-Football** (opcional) — dados de escalação em tempo real
- **Railway** — hospedagem

---

## Créditos

Baseado no projeto de aula do curso [nome do curso]. Evolução com foco em autonomia do agente e contexto em tempo real.
