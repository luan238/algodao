"""Coleta cotações de caroço de algodão (foco) e subprodutos (óleo e torta).

Fontes primárias, APIs públicas sem login:
- IMEA (Mato Grosso): https://api1.imea.com.br/api/v2/mobile/cadeias/1/cotacoes
  A API só traz o valor mais recente de cada indicador; o histórico cresce a cada execução.
- AIBA (Oeste da Bahia): https://aiba.org.br/wp-json/aiba/v1/quotes
  Traz histórico diário (até ~10 anos via parâmetro days).

Saída (formato longo, acumulativo, sem apagar o que já existe):
- data/caroco_algodao.csv
- data/subprodutos_algodao.csv
"""
from __future__ import annotations

import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parents[1]
DADOS = RAIZ / "data"
HEADERS = {"User-Agent": "Mozilla/5.0 (coletor-cotacoes-algodao; github.com/luan238/algodao)"}
IMEA_API = "https://api1.imea.com.br/api/v2/mobile/cadeias/1/{}"  # cadeia 1 = algodão
AIBA_API = "https://aiba.org.br/wp-json/aiba/v1/quotes"

COLUNAS = ["data", "produto", "fonte", "uf", "praca", "indicador", "frequencia",
           "valor", "unidade", "variacao_pct", "safra", "coletado_em"]
CHAVE = ["data", "produto", "fonte", "praca", "indicador", "safra", "unidade"]


def _sem_acento(txt: str) -> str:
    return unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower()


def _get_json(url: str, **params):
    for tentativa in range(3):
        try:
            print(f"  GET {url} ...", flush=True)
            r = requests.get(url, params=params, headers=HEADERS, timeout=(10, 40))
            r.raise_for_status()
            return r.json()
        except Exception as erro:  # noqa: BLE001
            if tentativa == 2:
                raise
            print(f"  tentativa {tentativa + 1} falhou ({erro}); repetindo...", flush=True)


def _produto_imea(nome: str) -> str | None:
    """Classifica indicadores de PREÇO do IMEA. Ignora produção, área, % comercializado etc."""
    n = _sem_acento(nome)
    if "preco" not in n:
        return None
    if "caroco de algodao" in n:
        return "caroco_algodao"
    if "oleo de algodao" in n:
        return "oleo_algodao"
    if "torta de algodao" in n:
        return "torta_algodao"
    return None


def coletar_imea(agora: str) -> pd.DataFrame:
    cot = pd.DataFrame(_get_json(IMEA_API.format("cotacoes")))
    ind = pd.DataFrame(_get_json(IMEA_API.format("indicadores")))
    nomes = ind.drop_duplicates("Id").set_index("Id")["Nome"].str.strip()
    cot["indicador"] = cot["IndicadorFinalId"].map(nomes)
    cot["produto"] = cot["indicador"].fillna("").map(_produto_imea)
    cot = cot[cot["produto"].notna()].copy()
    if cot.empty:
        raise RuntimeError("IMEA: nenhum indicador de preço de caroço/óleo/torta encontrado (API mudou?)")

    df = pd.DataFrame({
        "data": pd.to_datetime(cot["DataPublicacao"]).dt.date.astype(str),
        "produto": cot["produto"],
        "fonte": "IMEA",
        "uf": "MT",
        "praca": cot["Localidade"].str.strip(),
        "indicador": cot["indicador"],
        "frequencia": cot["indicador"].map(lambda n: "mensal" if "mensal" in _sem_acento(n) else "diaria"),
        "valor": pd.to_numeric(cot["Valor"], errors="coerce"),
        "unidade": cot["UnidadeSigla"],
        "variacao_pct": pd.to_numeric(cot["Variacao"], errors="coerce"),
        "safra": cot["Safra"].fillna(""),
        "coletado_em": agora,
    })
    # O IMEA publica 0.0 quando não há dado (ex.: macrorregião Norte); preço zero não faz sentido.
    return df[df["valor"].fillna(0) > 0].drop_duplicates()


def coletar_aiba(agora: str, dias: int = 3650) -> pd.DataFrame:
    j = _get_json(AIBA_API, commodity="algodao_caroco", days=dias)
    serie = pd.DataFrame(j.get("series", []))
    if serie.empty:
        raise RuntimeError("AIBA: série de caroço de algodão vazia (API mudou?)")
    serie["valor"] = pd.to_numeric(serie["price"], errors="coerce")
    serie = serie.sort_values("price_date")
    return pd.DataFrame({
        "data": serie["price_date"],
        "produto": "caroco_algodao",
        "fonte": "AIBA",
        "uf": "BA",
        "praca": "Oeste da Bahia",
        "indicador": "Preço de caroço de algodão disponível",
        "frequencia": "diaria",
        "valor": serie["valor"],
        "unidade": "R$/t",
        "variacao_pct": (serie["valor"].pct_change() * 100).round(2),
        "safra": "",
        "coletado_em": agora,
    })


def mesclar(novo: pd.DataFrame, arquivo: Path) -> int:
    """Junta com o histórico já gravado. Na mesma chave, fica a coleta mais recente."""
    novo = novo[COLUNAS]
    if arquivo.exists():
        antigo = pd.read_csv(arquivo, dtype={"safra": str}, keep_default_na=False)
        antes = len(antigo)
        tudo = pd.concat([antigo, novo], ignore_index=True)
    else:
        antes = 0
        tudo = novo
    tudo["safra"] = tudo["safra"].astype(str).replace("nan", "")
    tudo["valor"] = pd.to_numeric(tudo["valor"], errors="coerce").round(4)
    # Mesmo valor: mantém a 1ª coleta (coletado_em = quando apareceu). Valor revisado: fica o mais recente.
    tudo = (tudo.sort_values("coletado_em")
                .drop_duplicates(CHAVE + ["valor"], keep="first")
                .drop_duplicates(CHAVE, keep="last")
                .sort_values(["produto", "fonte", "praca", "indicador", "data"]))
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    tudo.to_csv(arquivo, index=False)
    return len(tudo) - antes


def main() -> int:
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    partes, falhas = [], []
    for nome, func in (("IMEA", coletar_imea), ("AIBA", coletar_aiba)):
        try:
            df = func(agora)
            partes.append(df)
            print(f"{nome}: {len(df)} linhas")
        except Exception as erro:  # noqa: BLE001
            falhas.append(nome)
            print(f"ERRO {nome}: {erro}")
    if partes:
        tudo = pd.concat(partes, ignore_index=True)
        n1 = mesclar(tudo[tudo["produto"] == "caroco_algodao"], DADOS / "caroco_algodao.csv")
        n2 = mesclar(tudo[tudo["produto"] != "caroco_algodao"], DADOS / "subprodutos_algodao.csv")
        print(f"Novas linhas -> caroço: {n1} | subprodutos: {n2}")
    # Falha de uma fonte não apaga nada; o workflow fica vermelho para avisar.
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
