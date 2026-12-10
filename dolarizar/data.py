"""Download the BCRA daily series needed for the dollarization arithmetic."""
import json
import urllib.request
from pathlib import Path

import pandas as pd

API_URL = ("https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{id}"
           "?desde={start}&hasta={end}&limit=3000&offset={offset}")

# BCRA API v4 variable ids. Peso stocks are in millions of pesos, reserves and flows in
# millions of US dollars, the exchange rate in pesos per dollar.
SERIES = {
    1: "gross_reserves",  # gross international reserves, stock (USD m)
    5: "fx_wholesale",  # wholesale reference exchange rate, Com. A 3500 (ARS per USD)
    15: "monetary_base",  # monetary base (ARS m)
    17: "currency_public",  # notes and coins held by the public (ARS m)
    91: "peso_deposits",  # peso deposits of the non-financial public and private sectors (ARS m)
    87: "time_deposits",  # peso time deposits, not CER-adjusted, public and private (ARS m)
    88: "time_deposits_cer",  # peso time deposits adjusted by CER/UVA, public and private (ARS m)
    100: "private_peso_deposits",  # peso deposits of the non-financial private sector (ARS m)
    96: "private_time_deposits",  # private peso time deposits, not CER-adjusted (ARS m)
    97: "private_time_deposits_cer",  # private peso time deposits, CER/UVA-adjusted (ARS m)
    109: "m2",  # M2: currency held by the public + peso current and savings accounts (ARS m)
    152: "bcra_repos",  # BCRA passive repos (ARS m)
    155: "leliq",  # LELIQ and NOTALIQ (ARS m)
    156: "lebac",  # LEBAC, NOBAC, LEGAR and LEMIN (ARS m)
    78: "fx_purchases",  # daily change in reserves from BCRA FX purchases (USD m)
    47: "fx_purchases_pesos",  # monetary effect of BCRA FX purchases from the private sector (ARS m)
    79: "intl_organisations",  # daily change in reserves from IMF and other organisations (USD m)
}
START = "2024-01-01"
# Last date requested from the API. Pinned so that `run.py --download` rebuilds the same
# vintage as the README; move it forward to update the analysis.
END = "2026-12-09"


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "cuanto-para-dolarizar"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def fetch_series(variable_id, start=START, end=END):
    rows, offset = [], 0
    while True:
        url = API_URL.format(id=variable_id, start=start, end=end, offset=offset)
        payload = json.loads(_get(url))
        page = payload["results"][0]["detalle"] if payload["results"] else []
        rows += page
        offset += len(page)
        if not page or offset >= payload["metadata"]["resultset"]["count"]:
            break
    if not rows:
        raise ValueError(f"BCRA series {variable_id} returned no data between {start} and {end}")
    series = pd.Series({pd.Timestamp(r["fecha"]): r["valor"] for r in rows}, dtype=float)
    return series.sort_index()


def download(folder):
    """Save a raw snapshot so results can be reproduced later."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame({name: fetch_series(i) for i, name in SERIES.items()})
    frame.to_csv(folder / "bcra_daily.csv", index_label="date")


def load(folder):
    return pd.read_csv(Path(folder) / "bcra_daily.csv", parse_dates=["date"], index_col="date")
