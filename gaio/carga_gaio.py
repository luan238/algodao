"""Carga das cotações de algodão (repositório luan238/algodao) para o Gaio DataOS.

Rodar dentro do Gaio (o objeto `bucket` é fornecido pelo Gaio).
Lê os CSVs públicos do GitHub e grava:
- T1_cotacao_caroco_algodao_IMEA_AIBA   (caroço: MT diário + macrorregiões mensais, BA diário)
- T2_cotacao_subprodutos_algodao_IMEA   (óleo e torta de algodão, MT)

Colunas: DATA, PRODUTO, FONTE, UF, PRACA, INDICADOR, FREQUENCIA, VALOR,
UNIDADE, VARIACAO_PCT, SAFRA, COLETADO_EM.
Nos painéis, filtre por INDICADOR ou FREQUENCIA (o IMEA tem preço diário e média mensal).
"""
import pandas as pd

BASE = "https://raw.githubusercontent.com/luan238/algodao/main/data/"

TABELAS = {
    "T1_cotacao_caroco_algodao_IMEA_AIBA": "caroco_algodao.csv",
    "T2_cotacao_subprodutos_algodao_IMEA": "subprodutos_algodao.csv",
}


def ler(arquivo: str) -> pd.DataFrame:
    df = pd.read_csv(BASE + arquivo, dtype=str, keep_default_na=False)
    df.columns = [c.upper() for c in df.columns]
    df["DATA"] = pd.to_datetime(df["DATA"]).dt.normalize()
    df["VALOR"] = pd.to_numeric(df["VALOR"], errors="coerce").astype(float)
    df["VARIACAO_PCT"] = pd.to_numeric(df["VARIACAO_PCT"], errors="coerce").astype(float)
    df["COLETADO_EM"] = pd.to_datetime(df["COLETADO_EM"], utc=True).dt.tz_localize(None)
    for c in ["PRODUTO", "FONTE", "UF", "PRACA", "INDICADOR", "FREQUENCIA", "UNIDADE", "SAFRA"]:
        df[c] = df[c].astype(str).str.strip()
    return df.dropna(subset=["VALOR"]).sort_values(["PRODUTO", "FONTE", "PRACA", "INDICADOR", "DATA"])


for tabela, arquivo in TABELAS.items():
    try:
        df = ler(arquivo)
    except Exception as erro:  # noqa: BLE001
        print(f"ERRO ao ler {arquivo}: {erro}. Tabela {tabela} mantida como estava.")
        continue
    if df.empty:
        print(f"AVISO: {arquivo} veio vazio. Tabela {tabela} mantida como estava.")
        continue

    print(f"\n{tabela}: {len(df)} linhas | {df['DATA'].min()} a {df['DATA'].max()}")
    ultimos = df.sort_values("DATA").groupby(["FONTE", "PRACA", "INDICADOR"]).tail(1)
    print(ultimos[["DATA", "FONTE", "PRACA", "INDICADOR", "VALOR", "UNIDADE"]].to_string(index=False))

    # Grava numa tabela temporária e só troca no fim: se algo falhar, a tabela antiga continua intacta.
    tmp = f"{tabela}_tmp"
    bucket.command(f"DROP TABLE IF EXISTS {tmp}")  # noqa: F821 (bucket vem do Gaio)
    bucket.create_df(tmp, df)  # noqa: F821
    bucket.insert_df(tmp, df)  # noqa: F821
    bucket.command(f"DROP TABLE IF EXISTS {tabela}")  # noqa: F821
    bucket.command(f"RENAME TABLE {tmp} TO {tabela}")  # noqa: F821
    print(f"Sucesso: {tabela} gravada.")

print("\nFim da carga das cotações de algodão.")
