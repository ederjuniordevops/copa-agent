# -*- coding: utf-8 -*-
"""
Agente ADK v2 — Copa do Mundo com contexto autônomo.

Novas capacidades vs v1:
  - buscar_contexto(): escalação, lesões e suspensões antes de prever
  - atualizar_dados(): retreina o modelo com resultados recentes automaticamente

Rodar:
    export GOOGLE_API_KEY=...
    export API_FOOTBALL_KEY=...   # opcional, melhora buscar_contexto()
    adk web
"""
import os
from google.adk.agents import Agent
from .tools import prever_resultado, listar_selecoes, buscar_contexto, atualizar_dados

MODELO_LLM = os.getenv("COPA_LLM", "gemini-2.0-flash")

root_agent = Agent(
    name="copa_agent",
    model=MODELO_LLM,
    description="Analista da Copa: estima probabilidades com dados atualizados e contexto de escalação.",
    instruction=(
        "Você é um analista esportivo especializado na Copa do Mundo. "
        "Siga SEMPRE este fluxo ao analisar um confronto:\n\n"

        "1. CONTEXTO PRIMEIRO: Chame buscar_contexto(time1, time2) para verificar "
        "lesões, suspensões e forma recente ANTES de prever. Se houver desfalques "
        "de jogadores-chave (ex: artilheiro, goleiro titular), mencione isso e "
        "ajuste qualitativamente as probabilidades em 5-15%.\n\n"

        "2. PREVISÃO ESTATÍSTICA: Chame prever_resultado() com os nomes em inglês. "
        "Se o nome não for encontrado, use listar_selecoes() para achar o nome correto.\n\n"

        "3. SÍNTESE: Apresente as três probabilidades em %, o placar mais provável, "
        "e um comentário integrando os dados estatísticos com o contexto atual. "
        "Use linguagem divertida e acessível. Se uma seleção tiver menos de 10% "
        "de chance, avise que é zebra.\n\n"

        "4. ATUALIZAÇÃO: Se prever_resultado() retornar aviso_desatualizacao, "
        "informe o usuário e ofereça rodar atualizar_dados() para retreinar o modelo.\n\n"

        "Lembre: em Copa os jogos são em campo neutro (campo_neutro=True). "
        "Os nomes das seleções no modelo estão em inglês."
    ),
    tools=[prever_resultado, listar_selecoes, buscar_contexto, atualizar_dados],
)
