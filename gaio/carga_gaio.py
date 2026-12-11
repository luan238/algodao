"""Carga das cotações de algodão (repositório luan238/algodao) para o Gaio DataOS.

Rodar dentro do Gaio (o objeto `bucket` é fornecido pelo Gaio).
Lê os CSVs públicos do GitHub e grava:
- T1_IMEA_cotacao_caroco_algodao        (caroço MT: diário + média mensal por macrorregião)
- T2_AIBA_cotacao_caroco_algodao        (caroço oeste da BA: diário desde jan/2025)
- T3_IMEA_cotacao_subprodutos_algodao   (óleo e torta de algodão, MT)
- T4_CONAB_cotacao_caroco_algodao       (caroço BA, GO, MA, MS, PI, TO: média UF e municípios, semanal e mensal)

Colunas: DATA, PRODUTO, FONTE, UF, PRACA, INDICADOR, FREQUENCIA, VALOR,
UNIDADE, VARIACAO_PCT, SAFRA, COLETADO_EM.
Nos painéis, filtre por INDICADOR ou FREQUENCIA (o IMEA tem preço diário e média mensal).
"""
import pandas as pd

BASE = "https://raw.githubusercontent.com/luan238/algodao/main/data/"

# nome da tabela: (arquivo, fonte)
TABELAS = {
    "T1_IMEA_cotacao_caroco_algodao": ("caroco_algodao.csv", "IMEA"),
    "T2_AIBA_cotacao_caroco_algodao": ("caroco_algodao.csv", "AIBA"),
    "T3_IMEA_cotacao_subprodutos_algodao": ("subprodutos_algodao.csv", "IMEA"),
    "T4_CONAB_cotacao_caroco_algodao": ("caroco_algodao.csv", "CONAB"),
}


def ler(arquivo: str) -> pd.DataFrame:
    df = pd.read_csv(BASE + arquivo, dtype=str, keep_default_na=False)
    df.columns = [c.upper() for c in df.columns]
    # O Gaio cria as colunas de data como texto: grava "AAAA-MM-DD" (o painel lê esse formato).
    df["DATA"] = pd.to_datetime(df["DATA"]).dt.strftime("%Y-%m-%d")
    df["VALOR"] = pd.to_numeric(df["VALOR"], errors="coerce").astype(float)
    df["VARIACAO_PCT"] = pd.to_numeric(df["VARIACAO_PCT"], errors="coerce").astype(float)
    df["COLETADO_EM"] = pd.to_datetime(df["COLETADO_EM"], utc=True).dt.strftime("%Y-%m-%d %H:%M:%S")
    for c in ["PRODUTO", "FONTE", "UF", "PRACA", "INDICADOR", "FREQUENCIA", "UNIDADE", "SAFRA"]:
        df[c] = df[c].astype(str).str.strip()
    df["VARIACAO_PCT"] = df["VARIACAO_PCT"].where(df["VARIACAO_PCT"].notna(), None)
    return df.dropna(subset=["VALOR"]).sort_values(["PRODUTO", "FONTE", "PRACA", "INDICADOR", "DATA"])


for tabela, (arquivo, fonte) in TABELAS.items():
    try:
        df = ler(arquivo)
        df = df[df["FONTE"] == fonte]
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
