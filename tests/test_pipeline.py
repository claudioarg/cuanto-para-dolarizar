import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

import run
from dolarizar import data

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "data" / "bcra_daily.csv"


def _page(rows, count):
    return json.dumps({"metadata": {"resultset": {"count": count}},
                       "results": [{"detalle": rows}] if rows else []}).encode()


def test_fetch_series_paginates(monkeypatch):
    pages = [_page([{"fecha": "2026-01-02", "valor": 2}], 2),
             _page([{"fecha": "2026-01-01", "valor": 1}], 2)]
    urls = []
    monkeypatch.setattr(data, "_get", lambda url: urls.append(url) or pages[len(urls) - 1])
    series = data.fetch_series(1)
    assert series.tolist() == [1, 2] and series.index.is_monotonic_increasing
    assert "offset=1" in urls[1] and f"hasta={data.END}" in urls[0]


def test_fetch_series_raises_on_empty(monkeypatch):
    monkeypatch.setattr(data, "_get", lambda url: _page([], 0))
    with pytest.raises(ValueError):
        data.fetch_series(1)


@pytest.mark.skipif(not SAVED.exists(), reason="saved BCRA data not available")
def test_main_end_to_end_on_saved_data(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(SAVED, tmp_path / "data")
    run.main([], tmp_path)  # no README in tmp_path, no network
    expected = {"coverage.csv": "conversion_rate_net", "net_reserve_range.csv": "narrow_gap_m",
                "options.csv": "gap_closed_m", "loan_frontier.csv": "loan_needed_m",
                "paths.csv": "bond_at_path_rate_m"}
    for name, column in expected.items():
        assert column in pd.read_csv(tmp_path / "results" / name).columns
    summary = json.loads((tmp_path / "results" / "summary.json").read_text())
    # Real-data invariants: purchases match the peso issuance in sign, net below gross.
    assert summary["illustrative_net_reserves_musd"] < summary["gross_reserves_musd"]
    assert summary["fx_purchases"]["pesos_issued_m"] > 0 < summary["fx_purchases"]["total_m"]
    assert (tmp_path / "results" / "coverage.png").exists()


def test_readme_blocks_are_replaced(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text("a\n<!-- results:x -->\nold\n<!-- /results:x -->\nb\n", encoding="utf-8")
    run.write_readme_blocks(readme, {"x": "new"})
    assert readme.read_text(encoding="utf-8") == "a\n<!-- results:x -->\nnew\n<!-- /results:x -->\nb\n"
    with pytest.raises(ValueError):
        run.write_readme_blocks(readme, {"missing": "y"})
