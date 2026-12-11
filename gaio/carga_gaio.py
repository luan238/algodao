"""Carga das cotações de algodão para o Gaio DataOS.

Lê os CSVs públicos do repositório luan238/algodao e devolve as tabelas:
- T1_cotacao_caroco_algodao_IMEA_AIBA   (foco: caroço de algodão, MT e BA)
- T2_cotacao_subprodutos_algodao_IMEA   (óleo e torta de algodão, MT)

Colunas: data, produto, fonte, uf, praca, indicador, frequencia, valor,
unidade, variacao_pct, safra, coletado_em.

Dica para os painéis: filtre por `indicador` (o IMEA mistura preço diário
"disponível" e "média mensal" na mesma tabela) e use `frequencia`.
"""
import pandas as pd

BASE = "https://raw.githubusercontent.com/luan238/algodao/main/data/"


def ler(arquivo: str) -> pd.DataFrame:
    df = pd.read_csv(BASE + arquivo, dtype={"safra": str}, keep_default_na=False)
    df["data"] = pd.to_datetime(df["data"])
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
    df["variacao_pct"] = pd.to_numeric(df["variacao_pct"], errors="coerce")
    return df


T1_cotacao_caroco_algodao_IMEA_AIBA = ler("caroco_algodao.csv")
T2_cotacao_subprodutos_algodao_IMEA = ler("subprodutos_algodao.csv")

if __name__ == "__main__":
    for nome in ("T1_cotacao_caroco_algodao_IMEA_AIBA", "T2_cotacao_subprodutos_algodao_IMEA"):
        df = globals()[nome]
        print(nome, df.shape, df["data"].min().date(), "->", df["data"].max().date())
