"""Requirement arithmetic for a full dollarization: how many dollars are needed to replace
the pesos, and how the gap to available reserves could be closed.

Every assumption lives in ASSUMPTIONS below. This is a requirement calculation, not a
forecast and not a recommendation.
"""
import pandas as pd

ASSUMPTIONS = {
    # Liabilities subtracted from gross reserves to get an illustrative "net" figure (USD m).
    # The BCRA does not publish net reserves. These are the latest itemised values found in
    # the press: consultancy 1816, quoted by iProfesional on 29 Nov 2025. They are a year old;
    # change them here to test other values. Deductions are applied cumulatively, in this
    # order, to build the net-reserve range.
    "net_deductions_musd": {
        "china_swap": 18291,  # activated part of the swap line with the People's Bank of China
        "dollar_reserve_requirements": 15897,  # banks' dollar deposits held at the BCRA (encajes)
    },
    # Option: external lenders. Absolute size of a new loan package in USD m (not a share of
    # the gap). It is a scale, not an estimate of available financing: it equals the IMF
    # Extended Fund Facility of April 2025.
    "imf_eff_2025_musd": 20000,
    # Option: conversion of time deposits into a long dollar bond instead of cash
    # (the "Plan Bonex" route of 1990). Share of private peso time deposits converted into bonds.
    "time_deposit_bond_share": 1.0,
    # Trailing window (days, ending at the snapshot date) used to measure the FX purchase pace.
    "purchase_window_days": 365,
    # Months over which FX purchases are assumed to continue at the observed pace.
    "purchase_horizon_months": 12,
    # Path B: months of Treasury-funded purchases before a loan covers the rest.
    "path_b_months": 6,
    # Snapshot may lag the latest reserves / exchange-rate observation by at most this many
    # calendar days; otherwise a stock series has probably stopped being published.
    "max_snapshot_lag_days": 10,
}

NARROW = "Base + BCRA peso securities and repos"
BROAD = "Currency + private peso deposits"

# Peso aggregates, from narrowest to broadest. Each is a sum of columns of the BCRA data.
AGGREGATES = {
    "Monetary base": ["monetary_base"],
    NARROW: ["monetary_base", "bcra_repos", "leliq", "lebac"],
    "M2 (currency + sight deposits)": ["m2"],
    BROAD: ["currency_public", "private_peso_deposits"],
    "Currency + all peso deposits (M3)": ["currency_public", "peso_deposits"],
}
STOCK_COLUMNS = ["gross_reserves", "fx_wholesale", "monetary_base", "currency_public",
                 "peso_deposits", "time_deposits", "time_deposits_cer", "private_peso_deposits",
                 "private_time_deposits", "private_time_deposits_cer", "m2", "bcra_repos",
                 "leliq", "lebac"]
# BCRA liabilities that are structurally zero today and may stop being published. After their
# last observation they count as 0 if that observation was 0, so the snapshot does not freeze.
ZERO_IF_STOPPED = ["bcra_repos", "leliq"]


def _fill_stopped_series(frame):
    frame = frame.copy()
    for col in ZERO_IF_STOPPED:
        values = frame[col]
        last = values.last_valid_index()
        if last is not None and values[last] == 0:
            frame.loc[frame.index > last, col] = 0.0
    return frame


def latest_snapshot(frame, max_lag_days=ASSUMPTIONS["max_snapshot_lag_days"]):
    """Last date on which every stock series is published; returns (date, values).
    Raises if that date lags the latest reserves or exchange-rate observation too much."""
    complete = _fill_stopped_series(frame)[STOCK_COLUMNS].dropna()
    if complete.empty:
        raise ValueError("no date with all stock series")
    date = complete.index.max()
    latest = max(frame[c].last_valid_index() for c in ["gross_reserves", "fx_wholesale"])
    lag = (latest - date).days
    if lag > max_lag_days:
        missing = [c for c in STOCK_COLUMNS if frame[c].last_valid_index() <= date]
        raise ValueError(f"snapshot {date.date()} is {lag} days older than the latest data; "
                         f"series not published after it: {missing}")
    snap = complete.loc[date]
    check_snapshot(snap)
    return date, snap


def check_snapshot(snap):
    """Basic sanity checks on the stock values; raises ValueError on failure."""
    problems = []
    if snap["fx_wholesale"] <= 0:
        problems.append("exchange rate not positive")
    if snap["gross_reserves"] <= 0:
        problems.append("gross reserves not positive")
    if snap["m2"] <= snap["currency_public"]:
        problems.append("M2 not above currency")
    if snap["currency_public"] + snap["peso_deposits"] <= snap["m2"]:
        problems.append("currency + deposits not above M2")
    if snap["private_peso_deposits"] > snap["peso_deposits"]:
        problems.append("private deposits above total deposits")
    if problems:
        raise ValueError("; ".join(problems))


def aggregate_pesos(snapshot, name):
    return float(sum(snapshot[c] for c in AGGREGATES[name]))


def dollars_needed(snapshot, fx_rate=None):
    """USD m needed to buy back each peso aggregate at a given exchange rate."""
    rate = snapshot["fx_wholesale"] if fx_rate is None else fx_rate
    if rate <= 0:
        raise ValueError("exchange rate must be positive")
    rows = []
    for name in AGGREGATES:
        pesos = aggregate_pesos(snapshot, name)
        rows.append({"aggregate": name, "pesos_bn": pesos / 1000, "usd_needed_m": pesos / rate})
    return pd.DataFrame(rows)


def net_reserves(gross, deductions):
    return gross - sum(deductions.values())


def rate_to_cover(pesos_m, dollars_m):
    """Exchange rate (ARS per USD) at which dollars_m buys back pesos_m; inf if no dollars."""
    if dollars_m <= 0:
        return float("inf")
    return pesos_m / dollars_m


def coverage_table(snapshot, deductions):
    """Dollars needed per aggregate against gross and illustrative net reserves."""
    gross = float(snapshot["gross_reserves"])
    net = net_reserves(gross, deductions)
    table = dollars_needed(snapshot)
    pesos_m = table["pesos_bn"] * 1000
    table["gap_vs_gross_m"] = table["usd_needed_m"] - gross
    table["gap_vs_net_m"] = table["usd_needed_m"] - net
    table["coverage_gross_pct"] = 100 * gross / table["usd_needed_m"]
    table["coverage_net_pct"] = 100 * net / table["usd_needed_m"]
    # Exchange rate at which current reserves alone would buy back the whole aggregate.
    table["conversion_rate_gross"] = [rate_to_cover(p, gross) for p in pesos_m]
    table["conversion_rate_net"] = [rate_to_cover(p, net) for p in pesos_m]
    return table


def narrow_gap(snapshot, deductions):
    """USD m gap between the narrow goal at today's rate and illustrative net reserves."""
    net = net_reserves(float(snapshot["gross_reserves"]), deductions)
    return aggregate_pesos(snapshot, NARROW) / float(snapshot["fx_wholesale"]) - net


def net_reserve_range(snapshot, deductions):
    """Net reserves and the narrow-goal gap as deductions are added one by one: a sensitivity
    of the net-reserve definition."""
    gross = float(snapshot["gross_reserves"])
    pesos = aggregate_pesos(snapshot, NARROW)
    rows, applied = [], {}
    steps = [("Gross reserves, no deductions", None)] + [(f"minus {k}", k) for k in deductions]
    for label, key in steps:
        if key is not None:
            applied[key] = deductions[key]
        net = net_reserves(gross, applied)
        rows.append({"definition": label, "deducted_m": sum(applied.values()), "net_reserves_m": net,
                     "narrow_gap_m": narrow_gap(snapshot, applied),
                     "narrow_conversion_rate": rate_to_cover(pesos, net)})
    return pd.DataFrame(rows)


def purchase_pace(frame, day, window_days=ASSUMPTIONS["purchase_window_days"]):
    """BCRA FX purchases over the trailing window that ends at `day` (inclusive): total in
    USD m, pesos issued for them (ARS m), months covered and average per month."""
    start = day - pd.Timedelta(days=window_days)
    data = frame.loc[(frame.index > start) & (frame.index <= day)]
    flows = data["fx_purchases"].dropna()
    if flows.empty or frame["fx_purchases"].first_valid_index() > start + pd.Timedelta(days=7):
        raise ValueError(f"FX purchase data does not cover the {window_days} days to {day.date()}")
    months = window_days * 12 / 365
    total = float(flows.sum())
    out = {"window_start": str((start + pd.Timedelta(days=1)).date()), "window_end": str(day.date()),
           "total_m": total, "months_covered": months, "per_month_m": total / months}
    if "fx_purchases_pesos" in data:
        out["pesos_issued_m"] = float(data["fx_purchases_pesos"].sum())
    if "intl_organisations" in data:
        out["intl_organisations_m"] = float(data["intl_organisations"].sum())
    return out


def months_to_close(gap, per_month):
    """Months of purchases needed to close a gap; 0 if no gap, inf if the pace is not positive."""
    if gap <= 0:
        return 0.0
    if per_month <= 0:
        return float("inf")
    return gap / per_month


def options(snapshot, pace, assumptions=ASSUMPTIONS):
    """Each way to close the gap for the narrow goal (base + BCRA peso liabilities, against
    illustrative net reserves): how many USD m it closes and what it requires.

    BCRA purchases paid with newly issued pesos add the same amount to the base as to
    reserves, so at a constant exchange rate they close none of the gap. Only purchases paid
    with pesos the Treasury withdraws from circulation (a fiscal surplus or new Treasury peso
    debt) close it."""
    rate = float(snapshot["fx_wholesale"])
    base = float(snapshot["monetary_base"])
    deductions = assumptions["net_deductions_musd"]
    net = net_reserves(float(snapshot["gross_reserves"]), deductions)
    gap = narrow_gap(snapshot, deductions)
    horizon = assumptions["purchase_horizon_months"]
    bought = pace["per_month_m"] * horizon
    pesos_bn = bought * rate / 1000
    conversion = rate_to_cover(aggregate_pesos(snapshot, NARROW), net)
    rows = [
        {"option": "FX purchases paid with new pesos (unsterilised)",
         "usd_bought_m": bought, "gap_closed_m": 0.0,
         "requires": f"issuing ARS {pesos_bn:,.0f} bn, which adds USD {bought:,.0f} m "
                     f"to the base to be converted"},
        {"option": "FX purchases funded by the Treasury (fiscal surplus or peso debt)",
         "usd_bought_m": bought, "gap_closed_m": bought,
         "requires": f"ARS {pesos_bn:,.0f} bn of Treasury pesos over {horizon} months "
                     f"({100 * bought * rate / base:.0f}% of today's base)"},
        {"option": "New loan from the IMF or other lenders",
         "usd_bought_m": 0.0, "gap_closed_m": float(assumptions["imf_eff_2025_musd"]),
         "requires": "a package the size of the April 2025 IMF EFF; adds external debt"},
        {"option": "Convert at a weaker exchange rate",
         "usd_bought_m": 0.0, "gap_closed_m": gap,
         "requires": f"conversion at {conversion:,.0f} ARS/USD, "
                     f"{100 * (conversion / rate - 1):.0f}% above today's rate"},
    ]
    table = pd.DataFrame(rows)
    table["share_of_gap_pct"] = 100 * table["gap_closed_m"] / gap
    return gap, table


def loan_frontier(snapshot, pace, assumptions=ASSUMPTIONS, step=3):
    """Narrow goal at today's rate: loan needed for each number of months of
    Treasury-funded purchases, from 0 to the purchase horizon."""
    rate = float(snapshot["fx_wholesale"])
    gap = narrow_gap(snapshot, assumptions["net_deductions_musd"])
    rows = []
    for months in range(0, assumptions["purchase_horizon_months"] + 1, step):
        bought = min(gap, months * pace["per_month_m"])
        rows.append({"months_of_purchases": months, "fx_purchases_m": bought,
                     "treasury_pesos_bn": bought * rate / 1000, "loan_needed_m": max(0.0, gap - bought)})
    return pd.DataFrame(rows)


def paths(snapshot, pace, assumptions=ASSUMPTIONS):
    """Combinations that add up to each goal, with what each requires. All purchases in the
    paths are Treasury-funded, because unsterilised purchases close no gap."""
    rate = float(snapshot["fx_wholesale"])
    net = net_reserves(float(snapshot["gross_reserves"]), assumptions["net_deductions_musd"])
    per_month = pace["per_month_m"]
    out = []

    narrow = aggregate_pesos(snapshot, NARROW)
    gap = narrow_gap(snapshot, assumptions["net_deductions_musd"])
    b_months = assumptions["path_b_months"]
    b_bought = min(gap, b_months * per_month)
    out += [
        {"goal": "Base + BCRA liabilities", "path": "A. Treasury-funded purchases only",
         "fx_purchases_m": gap, "loans_m": 0.0,
         "conversion_rate": rate, "months_of_purchases": months_to_close(gap, per_month)},
        {"goal": "Base + BCRA liabilities", "path": f"B. {b_months} months of Treasury-funded purchases + loan",
         "fx_purchases_m": b_bought, "loans_m": max(0.0, gap - b_bought),
         "conversion_rate": rate, "months_of_purchases": min(b_months, months_to_close(gap, per_month))},
        {"goal": "Base + BCRA liabilities", "path": "C. Weaker conversion rate only",
         "fx_purchases_m": 0.0, "loans_m": 0.0,
         "conversion_rate": rate_to_cover(narrow, net), "months_of_purchases": 0.0},
    ]

    broad = aggregate_pesos(snapshot, BROAD)
    time_dep = assumptions["time_deposit_bond_share"] * float(
        snapshot["private_time_deposits"] + snapshot["private_time_deposits_cer"])
    horizon = assumptions["purchase_horizon_months"]
    purchases = horizon * per_month
    loan = assumptions["imf_eff_2025_musd"]
    cash_left = broad - time_dep
    out += [
        {"goal": BROAD, "path": "D. Bonex + Treasury-funded purchases, rest by rate",
         "fx_purchases_m": purchases, "loans_m": 0.0, "time_dep_pesos": time_dep,
         "conversion_rate": rate_to_cover(cash_left, net + purchases),
         "months_of_purchases": float(horizon)},
        {"goal": BROAD, "path": "E. Bonex + Treasury-funded purchases + loan, rest by rate",
         "fx_purchases_m": purchases, "loans_m": loan, "time_dep_pesos": time_dep,
         "conversion_rate": rate_to_cover(cash_left, net + purchases + loan),
         "months_of_purchases": float(horizon)},
    ]
    table = pd.DataFrame(out)
    time_dep_pesos = table.pop("time_dep_pesos").fillna(0.0)
    # Bond size if time deposits convert at today's rate (the 1990 Bonex choice: bondholders
    # get a better rate than cash holders) and if they convert at the same rate as cash.
    table["bond_m"] = time_dep_pesos / rate
    table["bond_at_path_rate_m"] = time_dep_pesos / table["conversion_rate"]
    table["treasury_pesos_bn"] = table["fx_purchases_m"] * rate / 1000
    table["rate_vs_today_pct"] = 100 * (table["conversion_rate"] / rate - 1)
    return table
