# algodao

Coleta automática de cotações de **caroço de algodão** (foco), com óleo e torta de algodão como complemento, para carregar no Gaio DataOS.

## Fontes (primárias, APIs públicas sem login)

| Produto | Praça | Fonte | Frequência | Histórico |
| --- | --- | --- | --- | --- |
| Caroço (disponível) | Oeste da Bahia | AIBA (`aiba.org.br/wp-json/aiba/v1/quotes`) | diária | desde jan/2025 |
| Caroço (disponível) | Mato Grosso | IMEA (`api1.imea.com.br`, cadeia 1) | diária | acumula a partir de dez/2026* |
| Caroço (média mensal) | MT + macrorregiões (Centro-Sul, Médio-Norte, Nordeste, Noroeste, Oeste, Sudeste) | IMEA | mensal | o que a API expõe |
| Caroço (recebido pelo produtor e atacado) | Médias de BA, GO, MA, MS, PI e TO + municípios (Barreiras, Cristalina, Chapadão do Céu, Chapadão do Sul, Tasso Fragoso, Uruçuí, Baixa Grande do Ribeiro, Dianópolis) | CONAB – Preços Agropecuários (arquivos abertos) | semanal e mensal | ~12 meses e acumula* |
| Óleo de algodão (disponível) | Mato Grosso | IMEA | diária | acumula* |
| Torta de algodão | Mato Grosso | IMEA | diária | acumula* |

\* A API pública do IMEA só entrega o valor mais recente de cada indicador, e os arquivos da Conab cobrem só os meses recentes. Nos dois casos, o histórico cresce a cada execução.
O IMEA publica torta de algodão, não farelo.

## Como funciona

- `coletor/coletar.py` busca as fontes e acrescenta as linhas novas em `data/*.csv`, sem apagar o histórico. Na mesma chave (data, produto, fonte, praça, indicador, safra, unidade), fica a coleta mais recente.
- `.github/workflows/coletar.yml` roda nos dias úteis às 18:40 (Brasília) e faz commit dos dados. Para rodar na hora, use **Actions → Coletar cotações de algodão → Run workflow**.
- Se uma fonte falhar, a outra continua sendo gravada e o workflow fica vermelho para avisar.

## Saída

`data/caroco_algodao.csv` e `data/subprodutos_algodao.csv`, em formato longo:

`data, produto, fonte, uf, praca, indicador, frequencia, valor, unidade, variacao_pct, safra, coletado_em`

## Gaio

`gaio/carga_gaio.py` lê os CSVs pela URL raw do GitHub e gera:

- `T1_IMEA_cotacao_caroco_algodao`
- `T2_AIBA_cotacao_caroco_algodao`
- `T3_IMEA_cotacao_subprodutos_algodao`
- `T4_CONAB_cotacao_caroco_algodao`



## Rodar localmente

```bash
pip install -r requirements.txt
python coletor/coletar.py
```

## Aviso

Os dados pertencem ao IMEA e à AIBA. Use-os para análise interna, cite a fonte e respeite os termos de uso de cada instituição.
