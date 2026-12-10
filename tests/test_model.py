import math

import pandas as pd
import pytest

from dolarizar.model import (coverage_table, dollars_needed, latest_snapshot, loan_frontier,
                             months_to_close, narrow_gap, net_reserve_range, net_reserves,
                             options, paths, purchase_pace, rate_to_cover)

ASSUME = {"net_deductions_musd": {"china_swap": 30, "dollar_reserve_requirements": 10}, "imf_eff_2025_musd": 20,
          "time_deposit_bond_share": 1.0, "purchase_horizon_months": 12, "path_b_months": 6}


def snapshot(**over):
    values = {"gross_reserves": 100.0, "fx_wholesale": 10.0, "monetary_base": 800.0,
              "currency_public": 500.0, "peso_deposits": 1500.0, "time_deposits": 900.0,
              "time_deposits_cer": 100.0, "private_peso_deposits": 1300.0,
              "private_time_deposits": 700.0, "private_time_deposits_cer": 100.0, "m2": 1200.0,
              "bcra_repos": 100.0, "leliq": 0.0, "lebac": 100.0}
    values.update(over)
    return pd.Series(values)


def test_dollars_needed_divides_pesos_by_rate():
    table = dollars_needed(snapshot())
    assert table["usd_needed_m"].tolist() == [80, 100, 120, 180, 200]


def test_dollars_needed_rejects_bad_rate():
    with pytest.raises(ValueError):
        dollars_needed(snapshot(), fx_rate=0)


def test_coverage_and_conversion_rate():
    row = coverage_table(snapshot(), {"x": 40}).iloc[0]  # base: 800 pesos, USD 80 at rate 10
    assert row["gap_vs_gross_m"] == -20
    assert row["gap_vs_net_m"] == 20
    assert row["coverage_net_pct"] == pytest.approx(75)
    # 800 pesos with USD 60 of net reserves -> 13.33 pesos per dollar
    assert row["conversion_rate_net"] == pytest.approx(800 / 60)


def test_conversion_rate_inf_when_net_reserves_not_positive():
    table = coverage_table(snapshot(), {"x": 100})
    assert table["conversion_rate_net"].map(math.isinf).all()


def test_net_reserves_and_rate_to_cover():
    assert net_reserves(100, {"a": 30, "b": 10}) == 60
    assert rate_to_cover(600, 60) == 10
    assert math.isinf(rate_to_cover(600, 0))


def test_months_to_close_edge_cases():
    assert months_to_close(-5, 10) == 0
    assert months_to_close(30, 10) == 3
    assert math.isinf(months_to_close(30, 0))


def _frame(rows, idx):
    return pd.DataFrame(rows, index=pd.to_datetime(idx))


def test_latest_snapshot_uses_last_complete_date():
    frame = _frame([snapshot(), snapshot(monetary_base=float("nan"))], ["2026-01-01", "2026-01-02"])
    day, _ = latest_snapshot(frame)
    assert day == pd.Timestamp("2026-01-01")


def test_latest_snapshot_treats_stopped_zero_series_as_zero():
    frame = _frame([snapshot(), snapshot(leliq=float("nan"), bcra_repos=0.0)], ["2026-01-01", "2026-01-02"])
    frame.loc[pd.Timestamp("2026-01-01"), "bcra_repos"] = 0.0
    frame.loc[pd.Timestamp("2026-01-02"), "bcra_repos"] = float("nan")
    day, snap = latest_snapshot(frame)
    assert day == pd.Timestamp("2026-01-02") and snap["leliq"] == 0 and snap["bcra_repos"] == 0


def test_latest_snapshot_fails_when_a_series_stops():
    rows = [snapshot()] + [snapshot(m2=float("nan"))] * 2
    with pytest.raises(ValueError, match="m2"):
        latest_snapshot(_frame(rows, ["2026-01-01", "2026-01-05", "2026-01-20"]))


def test_latest_snapshot_sanity_checks():
    with pytest.raises(ValueError, match="M2"):
        latest_snapshot(_frame([snapshot(m2=400.0)], ["2026-01-01"]))


def test_purchase_pace_trailing_window_ends_at_snapshot():
    idx = pd.date_range("2025-01-01", "2026-03-31")
    frame = pd.DataFrame({"fx_purchases": 1.0, "intl_organisations": -1.0}, index=idx)
    day = pd.Timestamp("2026-01-05")  # January snapshot: the window still covers 365 days
    pace = purchase_pace(frame, day, window_days=365)
    assert pace["total_m"] == 365  # flows after the snapshot are excluded
    assert pace["per_month_m"] == pytest.approx(365 / 12)
    assert pace["intl_organisations_m"] == -365
    with pytest.raises(ValueError):
        purchase_pace(frame, pd.Timestamp("2025-03-01"), window_days=365)


def test_options_unsterilised_purchases_close_nothing():
    pace = {"per_month_m": 1.0}
    gap, table = options(snapshot(), pace, ASSUME)
    # narrow goal 1000 pesos / 10 = USD 100, net reserves 60 -> gap 40
    assert gap == pytest.approx(40) == narrow_gap(snapshot(), ASSUME["net_deductions_musd"])
    t = table.set_index("option")
    assert t.loc["FX purchases paid with new pesos (unsterilised)", "gap_closed_m"] == 0
    assert t.loc["FX purchases funded by the Treasury (fiscal surplus or peso debt)", "gap_closed_m"] == 12
    assert t.loc["Convert at a weaker exchange rate", "share_of_gap_pct"] == pytest.approx(100)
    assert not t.index.str.contains("reserve requirements").any()


def test_unsterilised_purchase_leaves_gap_unchanged():
    # Buying USD 5 with 50 new pesos raises reserves by 5 and the base by 50 pesos = USD 5.
    before = narrow_gap(snapshot(), {"x": 40})
    after = narrow_gap(snapshot(gross_reserves=105.0, monetary_base=850.0), {"x": 40})
    assert after == pytest.approx(before)


def test_net_reserve_range_is_cumulative():
    rng = net_reserve_range(snapshot(), ASSUME["net_deductions_musd"])
    assert rng["net_reserves_m"].tolist() == [100, 70, 60]
    assert rng["narrow_gap_m"].tolist() == pytest.approx([0, 30, 40])


def test_loan_frontier_adds_up():
    frontier = loan_frontier(snapshot(), {"per_month_m": 4.0}, ASSUME)
    total = frontier["fx_purchases_m"] + frontier["loan_needed_m"]
    assert total.tolist() == pytest.approx([40] * len(frontier))
    assert frontier["months_of_purchases"].tolist() == [0, 3, 6, 9, 12]


def test_paths_add_up_to_goal():
    pace = {"per_month_m": 2.0}
    table = paths(snapshot(), pace, ASSUME).set_index("path")
    a = table.loc["A. Treasury-funded purchases only"]
    assert a["fx_purchases_m"] == pytest.approx(40) and a["months_of_purchases"] == pytest.approx(20)
    assert a["treasury_pesos_bn"] == pytest.approx(40 * 10 / 1000)
    b = table.loc["B. 6 months of Treasury-funded purchases + loan"]
    assert b["fx_purchases_m"] + b["loans_m"] == pytest.approx(40)
    c = table.loc["C. Weaker conversion rate only"]
    assert c["conversion_rate"] * 60 == pytest.approx(1000)
    # Broad goal: 500 + 1300 private = 1800 pesos, 800 into bonds, 1000 cash covered by
    # net 60 + 24 purchases (+ 20 loan)
    d = table.loc["D. Bonex + Treasury-funded purchases, rest by rate"]
    assert d["conversion_rate"] == pytest.approx(1000 / 84)
    e = table.loc["E. Bonex + Treasury-funded purchases + loan, rest by rate"]
    assert e["conversion_rate"] == pytest.approx(1000 / 104)
    assert e["conversion_rate"] * (60 + 24 + 20) + e["bond_m"] * 10 == pytest.approx(1800)
    assert e["bond_at_path_rate_m"] == pytest.approx(800 / e["conversion_rate"])
