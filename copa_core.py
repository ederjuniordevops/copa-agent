# -*- coding: utf-8 -*-
"""
Nucleo do modelo Poisson / Dixon-Coles para o Projeto da Copa.

Funcoes:
  carregar_dados()  -> DataFrame com os jogos (ja ponderados no tempo)
  ajustar_modelo()  -> estima ataque/defesa/mando por Maxima Verossimilhanca
  prever_jogo()     -> P(vitoria/empate/derrota) de um confronto
  salvar_modelo() / carregar_modelo() -> cache em pickle

Os paths sao resolvidos em relacao a ESTE arquivo, para a API e o agente
funcionarem de qualquer diretorio de trabalho.
"""
import os
import pickle
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

DIR = os.path.dirname(os.path.abspath(__file__))
CAMINHO_CSV = os.path.join(DIR, "results.csv")
CAMINHO_PKL = os.path.join(DIR, "modelo01.pkl")

ANOS_HISTORICO = 8
MEIA_VIDA_DIAS = 365


def carregar_dados(caminho=CAMINHO_CSV):
    df = pd.read_csv(caminho, parse_dates=["date"])
    df = df.dropna(subset=["home_score", "away_score"])
    df["home_score"] = df["home_score"].astype(int)
    df["away_score"] = df["away_score"].astype(int)
    corte = df["date"].max() - pd.Timedelta(days=365 * ANOS_HISTORICO)
    df = df[df["date"] >= corte].copy()
    idade = (df["date"].max() - df["date"]).dt.days
    df["peso"] = 0.5 ** (idade / MEIA_VIDA_DIAS)
    return df.reset_index(drop=True)


def _tau(hg, ag, lh, la, rho):
    """Correcao de Dixon-Coles para placares baixos (0-0,0-1,1-0,1-1)."""
    out = np.ones_like(np.asarray(lh, dtype=float))
    out = np.where((hg == 0) & (ag == 0), 1 - lh * la * rho, out)
    out = np.where((hg == 0) & (ag == 1), 1 + lh * rho, out)
    out = np.where((hg == 1) & (ag == 0), 1 + la * rho, out)
    out = np.where((hg == 1) & (ag == 1), 1 - rho, out)
    return out


def ajustar_modelo(df=None):
    if df is None:
        df = carregar_dados()
    times = sorted(set(df["home_team"]) | set(df["away_team"]))
    idx = {t: i for i, t in enumerate(times)}
    n = len(times)
    hi = df["home_team"].map(idx).values
    ai = df["away_team"].map(idx).values
    hg = df["home_score"].values
    ag = df["away_score"].values
    w = df["peso"].values

    def nll(p):
        atk = p[:n]; dfs = p[n:2 * n]; mando = p[2 * n]; rho = p[2 * n + 1]
        lh = np.exp(atk[hi] - dfs[ai] + mando)
        la = np.exp(atk[ai] - dfs[hi])
        ll = (poisson.logpmf(hg, lh) + poisson.logpmf(ag, la)
              + np.log(np.clip(_tau(hg, ag, lh, la, rho), 1e-10, None)))
        return -(w * ll).sum() + 100.0 * (atk.mean() ** 2)

    x0 = np.concatenate([np.zeros(n), np.zeros(n), [0.25], [-0.05]])
    res = minimize(nll, x0, method="L-BFGS-B", options={"maxiter": 500})
    return {
        "times": times, "idx": idx,
        "ataque": res.x[:n], "defesa": res.x[n:2 * n],
        "mando": float(res.x[2 * n]), "rho": float(res.x[2 * n + 1]),
        "n_jogos": int(len(df)),
        "treinado_ate": str(df["date"].max().date()),
    }


def prever_jogo(modelo, casa, fora, campo_neutro=True, max_gols=10):
    idx = modelo["idx"]
    if casa not in idx or fora not in idx:
        faltando = [t for t in (casa, fora) if t not in idx]
        raise ValueError(f"Sem dados recentes para: {faltando}")
    ic, ifa = idx[casa], idx[fora]
    mando = 0.0 if campo_neutro else modelo["mando"]
    lh = float(np.exp(modelo["ataque"][ic] - modelo["defesa"][ifa] + mando))
    la = float(np.exp(modelo["ataque"][ifa] - modelo["defesa"][ic]))
    rho = modelo["rho"]
    h = np.arange(0, max_gols + 1)
    M = poisson.pmf(h, lh)[:, None] * poisson.pmf(h, la)[None, :]
    for (x, y) in [(0, 0), (0, 1), (1, 0), (1, 1)]:
        M[x, y] *= float(_tau(np.array(x), np.array(y), lh, la, rho))
    M /= M.sum()
    placar = np.unravel_index(M.argmax(), M.shape)
    return {
        "casa": casa, "fora": fora, "campo_neutro": campo_neutro,
        "prob_vitoria_casa": round(float(np.tril(M, -1).sum()), 4),
        "prob_empate": round(float(np.trace(M)), 4),
        "prob_vitoria_fora": round(float(np.triu(M, 1).sum()), 4),
        "gols_esperados_casa": round(lh, 2),
        "gols_esperados_fora": round(la, 2),
        "placar_mais_provavel": f"{placar[0]}-{placar[1]}",
    }


def listar_times(modelo):
    return modelo["times"]


def salvar_modelo(modelo, caminho=CAMINHO_PKL):
    with open(caminho, "wb") as f:
        pickle.dump(modelo, f)


def carregar_modelo(caminho=CAMINHO_PKL, treinar_se_faltar=True):
    if os.path.exists(caminho):
        with open(caminho, "rb") as f:
            return pickle.load(f)
    if treinar_se_faltar:
        modelo = ajustar_modelo()
        salvar_modelo(modelo, caminho)
        return modelo
    raise FileNotFoundError(f"modelo.pkl nao encontrado em {caminho}. Rode treinar.py.")
