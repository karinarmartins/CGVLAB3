"""Baixa do Data Commons (https://datacommons.org) a série histórica de emissões de CO2 por país.

Variáveis (série anual, ANO_INI..ANO_FIM):
  - Annual_Amount_Emissions_CarbonDioxide  -> emissões totais de CO2 (toneladas/ano; fonte OECD)
  - Count_Person                           -> população (para calcular a emissão per capita)
Também baixa a série do total mundial (entidade "Earth"), o nome e o continente de cada país.

O período começa em 1990 porque antes disso a fonte não traz Rússia, Ucrânia e demais
ex-repúblicas soviéticas (a URSS não aparece como país); de 1990 a 2023 a cobertura é completa.

Uso:  python baixar_dados.py   (gera serie_co2.csv e mundo_co2.csv nesta pasta)
"""

from pathlib import Path

import pandas as pd
import requests

API = "https://datacommons.org/api"
PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "serie_co2.csv"
SAIDA_MUNDO = PASTA / "mundo_co2.csv"
ANO_INI, ANO_FIM = 1990, 2023

VAR_CO2 = "Annual_Amount_Emissions_CarbonDioxide"
VAR_POP = "Count_Person"

CONTINENTES = {
    "africa": "África",
    "asia": "Ásia",
    "europe": "Europa",
    "northamerica": "América do Norte",
    "southamerica": "América do Sul",
    "oceania": "Oceania",
}


def get(caminho, params):
    r = requests.get(f"{API}/{caminho}", params=params, timeout=180)
    r.raise_for_status()
    return r.json()


def series_por_pais(variavel):
    """{dcid: {ano: valor}} para todos os países da Terra."""
    dados = get(
        "observations/series/within",
        {"parentEntity": "Earth", "childType": "Country", "variables": [variavel]},
    )["data"][variavel]
    return {dcid: {int(o["date"][:4]): o["value"] for o in s["series"]} for dcid, s in dados.items()}


def em_lotes(seq, n=100):
    for i in range(0, len(seq), n):
        yield seq[i : i + n]


def nomes(dcids):
    out = {}
    for lote in em_lotes(dcids):
        out.update(get("place/name", {"dcids": lote}))
    return out


def continentes(dcids):
    out = {}
    for lote in em_lotes(dcids):
        for dcid, pais in get("node/propvals/out", {"dcids": lote, "prop": "containedInPlace"}).items():
            for p in pais:
                if "Continent" in p.get("types", []) and p["dcid"] in CONTINENTES:
                    out[dcid] = CONTINENTES[p["dcid"]]
                    break
    return out


def main():
    co2 = series_por_pais(VAR_CO2)
    pop = series_por_pais(VAR_POP)
    anos = range(ANO_INI, ANO_FIM + 1)

    linhas = []
    for dcid, serie in co2.items():
        for ano in anos:
            if ano in serie:
                linhas.append({"dcid": dcid, "ano": ano, "co2_t": serie[ano],
                               "populacao": pop.get(dcid, {}).get(ano)})
    df = pd.DataFrame(linhas)
    # população faltante num ano isolado: interpola/estende dentro do próprio país
    df = df.sort_values(["dcid", "ano"])
    df["populacao"] = df.groupby("dcid")["populacao"].transform(
        lambda s: s.interpolate(limit_direction="both"))

    dcids = sorted(df.dcid.unique())
    df["pais_en"] = df.dcid.map(nomes(dcids))
    df["continente"] = df.dcid.map(continentes(dcids))
    df["iso3"] = df.dcid.str.replace("country/", "", regex=False)
    df.to_csv(SAIDA, index=False, encoding="utf-8")

    mundo = get("observations/series", {"entities": ["Earth"], "variables": [VAR_CO2]})
    serie_mundo = mundo["data"][VAR_CO2]["Earth"]["series"]
    pd.DataFrame(
        [{"ano": int(o["date"][:4]), "co2_t": o["value"]} for o in serie_mundo
         if ANO_INI <= int(o["date"][:4]) <= ANO_FIM]
    ).to_csv(SAIDA_MUNDO, index=False)

    n_ano = df.groupby("ano").dcid.nunique()
    print(f"{df.dcid.nunique()} países, {ANO_INI}-{ANO_FIM} "
          f"({n_ano.min()}-{n_ano.max()} países por ano) -> {SAIDA.name}, {SAIDA_MUNDO.name}")


if __name__ == "__main__":
    main()
