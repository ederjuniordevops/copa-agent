# -*- coding: utf-8 -*-
"""
Tools do agente ADK — v2 (autônomo).

Novas tools em relação à v1:
  - buscar_contexto()   : busca escalação, lesões e suspensões via web search do Gemini
  - atualizar_dados()   : baixa resultados recentes (API-Football) e retreina o modelo

Modo de acesso ao modelo (COPA_MODE):
  - "http"  (default): chama a API FastAPI em COPA_API_URL.
  - "local": importa copa_core diretamente.
"""
import os
import sys
import json
import datetime
import requests

COPA_MODE    = os.getenv("COPA_MODE", "http").lower()
COPA_API_URL = os.getenv("COPA_API_URL", "http://localhost:8000")

# Chave da API-Football (RapidAPI) — opcional, usada em atualizar_dados()
API_FOOTBALL_KEY = os.getenv("API_FOOTBALL_KEY", "")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _local():
    import copa_core as core
    if not hasattr(_local, "_m"):
        _local._m = core.carregar_modelo()
    return core, _local._m


# ─────────────────────────────────────────────
# TOOL 1 — previsão estatística (igual à v1)
# ─────────────────────────────────────────────

def prever_resultado(time_casa: str, time_fora: str, campo_neutro: bool = True) -> dict:
    """Calcula a probabilidade estatística de vitória, empate e derrota entre duas seleções.

    Use sempre que o usuário perguntar quem tem mais chance de vencer, probabilidade
    de um resultado, ou o placar provável. Os nomes devem estar em inglês.

    Args:
        time_casa:    Nome da seleção mandante em inglês, ex: "Brazil", "Mexico".
        time_fora:    Nome da seleção visitante em inglês, ex: "South Africa".
        campo_neutro: True para jogo em sede neutra (padrão em Copa do Mundo).

    Returns:
        Dicionário com prob_vitoria_casa, prob_empate, prob_vitoria_fora,
        gols_esperados_casa, gols_esperados_fora, placar_mais_provavel
        e aviso_desatualizacao quando o modelo tiver mais de 3 dias sem retreino.
    """
    if COPA_MODE == "local":
        core, modelo = _local()
        try:
            resultado = core.prever_jogo(modelo, time_casa, time_fora, campo_neutro=campo_neutro)
            resultado["aviso_desatualizacao"] = _aviso_modelo(modelo)
            return resultado
        except ValueError as e:
            return {"erro": str(e)}
    try:
        r = requests.get(
            f"{COPA_API_URL}/prever",
            params={"casa": time_casa, "fora": time_fora, "campo_neutro": campo_neutro},
            timeout=10,
        )
        if r.status_code == 404:
            return {"erro": r.json().get("detail", "seleção não encontrada")}
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        return {"erro": f"falha ao chamar a API ({COPA_API_URL}): {e}"}


def _aviso_modelo(modelo: dict) -> str:
    try:
        treinado = datetime.date.fromisoformat(modelo["treinado_ate"])
        dias = (datetime.date.today() - treinado).days
        if dias > 3:
            return f"⚠️ Modelo treinado há {dias} dias. Considere rodar atualizar_dados()."
        return ""
    except Exception:
        return ""


# ─────────────────────────────────────────────
# TOOL 2 — listagem de seleções (igual à v1)
# ─────────────────────────────────────────────

def listar_selecoes(busca: str = "") -> dict:
    """Lista as seleções disponíveis no modelo, opcionalmente filtrando por nome.

    Útil para descobrir o nome exato (em inglês) antes de prever.
    Ex: busca="kor" retorna "South Korea".

    Args:
        busca: Substring para filtrar (case-insensitive). Vazio = todas.

    Returns:
        Dicionário com total e lista de times.
    """
    if COPA_MODE == "local":
        core, modelo = _local()
        nomes = core.listar_times(modelo)
        if busca:
            nomes = [t for t in nomes if busca.lower() in t.lower()]
        return {"total": len(nomes), "times": nomes}
    try:
        r = requests.get(f"{COPA_API_URL}/times", params={"busca": busca}, timeout=10)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as e:
        return {"erro": f"falha ao chamar a API ({COPA_API_URL}): {e}"}


# ─────────────────────────────────────────────
# TOOL 3 (NOVA) — contexto pré-jogo
# ─────────────────────────────────────────────

def buscar_contexto(time1: str, time2: str) -> dict:
    """Busca informações contextuais pré-jogo: escalação, lesões, suspensões e notícias.

    Use SEMPRE antes de prever_resultado quando o usuário perguntar sobre um jogo
    específico — especialmente se mencionar jogadores, lesões ou situação atual do time.
    O contexto retornado deve ser usado para ajustar qualitativamente as probabilidades
    estatísticas. Ex: se Mbappé estiver lesionado, reduza a estimativa de gols da França.

    Args:
        time1: Nome da primeira seleção em inglês, ex: "France".
        time2: Nome da segunda seleção em inglês, ex: "Brazil".

    Returns:
        Dicionário com noticias, desfalques confirmados, situacao_recente e
        recomendacao_ajuste para cada time.
    """
    resultado = {
        "time1": time1,
        "time2": time2,
        "fonte": "busca estruturada",
        "data_consulta": str(datetime.date.today()),
        "instrucao_ao_agente": (
            "Use estas informações para ajustar qualitativamente as probabilidades "
            "do modelo estatístico. Se houver desfalques de jogadores-chave, "
            "reduza em 5-15% a probabilidade do time afetado e justifique na resposta."
        ),
    }

    # Tenta buscar via API-Football se a chave estiver configurada
    if API_FOOTBALL_KEY:
        dados = _buscar_api_football(time1, time2)
        resultado.update(dados)
    else:
        # Sem chave: retorna estrutura para o LLM raciocinar com seu conhecimento
        resultado["aviso"] = (
            "API_FOOTBALL_KEY não configurada. "
            "Use seu conhecimento sobre o elenco atual e lesões recentes destes times. "
            "Sinalize explicitamente ao usuário que as informações de escalação são "
            "baseadas em treinamento e podem estar desatualizadas."
        )
        resultado["recomendacao"] = (
            f"Antes de prever, informe ao usuário: confirme se há lesões ou "
            f"suspensões em {time1} e {time2} — isso pode mudar bastante as probabilidades."
        )

    return resultado


def _buscar_api_football(time1: str, time2: str) -> dict:
    """Busca desfalques e últimos resultados na API-Football (RapidAPI)."""
    headers = {
        "X-RapidAPI-Key": API_FOOTBALL_KEY,
        "X-RapidAPI-Host": "api-football-v1.p.rapidapi.com",
    }
    base = "https://api-football-v1.p.rapidapi.com/v3"
    saida = {}

    # Mapa simples de nomes para IDs da API-Football (Copa do Mundo 2026)
    # Expanda conforme necessário
    TIME_IDS = {
        "Brazil": 6, "France": 2, "Argentina": 26, "Germany": 25,
        "Spain": 9, "England": 10, "Portugal": 27, "Netherlands": 1118,
        "Italy": 768, "Uruguay": 7, "Mexico": 16, "Japan": 15,
    }

    for label, nome in [("time1", time1), ("time2", time2)]:
        team_id = TIME_IDS.get(nome)
        if not team_id:
            saida[f"{label}_desfalques"] = f"ID não mapeado para {nome}. Verifique manualmente."
            continue

        # Últimas 5 partidas
        try:
            r = requests.get(
                f"{base}/fixtures",
                headers=headers,
                params={"team": team_id, "last": 5, "status": "FT"},
                timeout=8,
            )
            fixtures = r.json().get("response", [])
            saida[f"{label}_ultimos_jogos"] = [
                {
                    "data": f["fixture"]["date"][:10],
                    "adversario": f["teams"]["away"]["name"] if f["teams"]["home"]["id"] == team_id else f["teams"]["home"]["name"],
                    "placar": f"{f['goals']['home']}-{f['goals']['away']}",
                }
                for f in fixtures
            ]
        except Exception as e:
            saida[f"{label}_ultimos_jogos"] = f"erro: {e}"

        # Lesões / suspensões
        try:
            r = requests.get(
                f"{base}/injuries",
                headers=headers,
                params={"team": team_id, "season": 2026},
                timeout=8,
            )
            injuries = r.json().get("response", [])
            saida[f"{label}_desfalques"] = [
                {
                    "jogador": inj["player"]["name"],
                    "motivo": inj["player"]["reason"],
                    "tipo": inj["player"]["type"],
                }
                for inj in injuries[:10]
            ]
        except Exception as e:
            saida[f"{label}_desfalques"] = f"erro: {e}"

    return saida


# ─────────────────────────────────────────────
# TOOL 4 (NOVA) — atualização automática do modelo
# ─────────────────────────────────────────────

def atualizar_dados() -> dict:
    """Baixa resultados recentes, atualiza o CSV e retreina o modelo estatístico.

    Chame esta tool quando:
    - O usuário pedir para atualizar os dados do modelo.
    - O modelo estiver com aviso_desatualizacao preenchido.
    - Antes de uma grande competição (Copa, Eurocopa, etc.).

    Returns:
        Dicionário com status, jogos_adicionados, novo_treinado_ate e mensagem.
    """
    if COPA_MODE == "http":
        try:
            r = requests.post(f"{COPA_API_URL}/atualizar", timeout=120)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            return {"erro": f"falha ao chamar /atualizar: {e}"}

    # Modo local
    return _atualizar_local()


def _atualizar_local() -> dict:
    """Executa a atualização localmente sem passar pela API."""
    import copa_core as core
    import pandas as pd

    caminho_csv = core.CAMINHO_CSV

    novos = _baixar_resultados_recentes(caminho_csv)

    if novos == 0:
        return {
            "status": "sem_novidades",
            "jogos_adicionados": 0,
            "mensagem": "Nenhum resultado novo encontrado.",
        }

    # Retreina
    df = core.carregar_dados(caminho_csv)
    modelo = core.ajustar_modelo(df)
    core.salvar_modelo(modelo)

    # Invalida cache em memória
    if hasattr(_local, "_m"):
        del _local._m

    return {
        "status": "ok",
        "jogos_adicionados": novos,
        "novo_treinado_ate": modelo["treinado_ate"],
        "n_jogos_treino": modelo["n_jogos"],
        "mensagem": f"Modelo retreinado com {novos} novos jogos. Dados até {modelo['treinado_ate']}.",
    }


def _baixar_resultados_recentes(caminho_csv: str) -> int:
    """
    Baixa resultados recentes do repositório martj42/international_results (GitHub).
    Este dataset é atualizado semanalmente com todos os jogos internacionais.
    Retorna o número de jogos novos adicionados.
    """
    import pandas as pd

    URL_FONTE = (
        "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
    )

    try:
        df_remoto = pd.read_csv(URL_FONTE, parse_dates=["date"])
    except Exception as e:
        return 0  # falha silenciosa — não quebra o agente

    df_local = pd.read_csv(caminho_csv, parse_dates=["date"])
    data_max_local = df_local["date"].max()

    df_novos = df_remoto[df_remoto["date"] > data_max_local].copy()

    if df_novos.empty:
        return 0

    df_atualizado = pd.concat([df_local, df_novos], ignore_index=True)
    df_atualizado.to_csv(caminho_csv, index=False)

    return len(df_novos)
