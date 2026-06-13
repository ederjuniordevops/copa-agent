# -*- coding: utf-8 -*-
"""
API REST v2 — Copa do Mundo (FastAPI).

Novos endpoints vs v1:
  POST /atualizar  — baixa resultados recentes e retreina o modelo

Rodar:
    uvicorn api:app --reload --port 8000
Docs: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel, Field
import copa_core as core
from copa_agent.tools import _baixar_resultados_recentes

ESTADO = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    ESTADO["modelo"] = core.carregar_modelo()
    yield
    ESTADO.clear()


app = FastAPI(
    title="Copa do Mundo — API de Previsão v2",
    description="Probabilidade via Poisson/Dixon-Coles com atualização automática.",
    version="2.0.0",
    lifespan=lifespan,
)


class Previsao(BaseModel):
    casa: str
    fora: str
    campo_neutro: bool
    prob_vitoria_casa: float = Field(..., description="P(mandante vence)")
    prob_empate: float
    prob_vitoria_fora: float = Field(..., description="P(visitante vence)")
    gols_esperados_casa: float
    gols_esperados_fora: float
    placar_mais_provavel: str


class StatusAtualizacao(BaseModel):
    status: str
    jogos_adicionados: int
    novo_treinado_ate: str | None = None
    mensagem: str


@app.get("/health")
def health():
    m = ESTADO.get("modelo")
    return {
        "status": "ok" if m else "carregando",
        "n_selecoes": len(m["times"]) if m else 0,
        "n_jogos_treino": m["n_jogos"] if m else 0,
        "treinado_ate": m["treinado_ate"] if m else None,
    }


@app.get("/times")
def times(busca: str = Query(None)):
    nomes = core.listar_times(ESTADO["modelo"])
    if busca:
        nomes = [t for t in nomes if busca.lower() in t.lower()]
    return {"total": len(nomes), "times": nomes}


@app.get("/prever", response_model=Previsao)
def prever(
    casa: str = Query(...),
    fora: str = Query(...),
    campo_neutro: bool = Query(True),
):
    try:
        return core.prever_jogo(ESTADO["modelo"], casa, fora, campo_neutro=campo_neutro)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/atualizar", response_model=StatusAtualizacao)
def atualizar():
    """Baixa resultados recentes do GitHub e retreina o modelo."""
    novos = _baixar_resultados_recentes(core.CAMINHO_CSV)
    if novos == 0:
        return StatusAtualizacao(
            status="sem_novidades",
            jogos_adicionados=0,
            mensagem="Nenhum resultado novo encontrado.",
        )
    df = core.carregar_dados()
    modelo = core.ajustar_modelo(df)
    core.salvar_modelo(modelo)
    ESTADO["modelo"] = modelo
    return StatusAtualizacao(
        status="ok",
        jogos_adicionados=novos,
        novo_treinado_ate=modelo["treinado_ate"],
        mensagem=f"Modelo retreinado com {novos} novos jogos.",
    )
