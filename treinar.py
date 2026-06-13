# -*- coding: utf-8 -*-
"""Treina o modelo uma vez e salva em modelo.pkl (cache para a API)."""
import copa_core as core

if __name__ == "__main__":
    print("Carregando dados e ajustando modelo...")
    df = core.carregar_dados()
    modelo = core.ajustar_modelo(df)
    core.salvar_modelo(modelo)
    print(f"OK. {modelo['n_jogos']} jogos, treinado ate {modelo['treinado_ate']}.")
    print(f"Mando={modelo['mando']:.3f}  Rho={modelo['rho']:.3f}  "
          f"{len(modelo['times'])} selecoes.")
    print(f"Salvo em: {core.CAMINHO_PKL}")
