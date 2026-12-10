"""Rebuild every table and figure, and the generated blocks of README.md.
Usage: python run.py [--download]"""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dolarizar.data import END, download, load
from dolarizar.model import (ASSUMPTIONS, BROAD, NARROW, coverage_table, latest_snapshot,
                             loan_frontier, net_reserve_range, net_reserves, options, paths,
                             purchase_pace)

ROOT = Path(__file__).parent


def _n(x, digits=0):
    return "∞" if math.isinf(x) else f"{x:,.{digits}f}"


def _gap(x):
    return f"a gap of USD {_n(x)} m" if x > 0 else f"a surplus of USD {_n(-x)} m"


def _md(rows, header, align):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(align) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def readme_blocks(day, snap, gross, net, pace, cover, rng, gap, opts, frontier, combos):
    rate = float(snap["fx_wholesale"])
    c = cover.set_index("aggregate")
    base, broad = c.loc["Monetary base"], c.loc[BROAD]
    blocks = {}
    blocks["headline"] = (
        f"- Gross reserves (USD {_n(gross)} m) exceed the monetary base at today's rate "
        f"(USD {_n(base['usd_needed_m'])} m), but illustrative net reserves (USD {_n(net)} m) "
        f"cover only {base['coverage_net_pct']:.0f}% of it.\n"
        f"- Covering currency plus all private peso deposits needs USD {_n(broad['usd_needed_m'])} m, "
        f"{broad['usd_needed_m'] / gross:.1f} times gross reserves.\n"
        f"- BCRA dollar purchases paid with new pesos do not close the gap: each dollar bought "
        f"adds a dollar's worth of pesos to convert. Only Treasury-funded purchases, loans or a "
        f"weaker conversion rate do.\n\n"
        f"Main caveat: the BCRA does not publish net reserves. The net figure here subtracts two "
        f"third-party estimates from November 2025. Depending on which deductions are made, the "
        f"narrow goal goes from {_gap(rng['narrow_gap_m'].min())} to {_gap(rng['narrow_gap_m'].max())} "
        f"(see the net-reserve table).")
    blocks["coverage"] = (
        f"Snapshot {day.date()}, ARS {rate:,.2f} per USD.\n\n" + _md(
            [[r.aggregate, _n(r.pesos_bn), _n(r.usd_needed_m), f"{r.coverage_gross_pct:.1f}%",
              f"{r.coverage_net_pct:.1f}%", _n(r.conversion_rate_gross), _n(r.conversion_rate_net)]
             for r in cover.itertuples()],
            ["Peso aggregate", "Pesos (ARS bn)", "USD needed (m)", "Covered by gross reserves",
             "Covered by illustrative net", "Conversion rate with gross", "Conversion rate with net"],
            ["---"] + ["---:"] * 6))
    blocks["netrange"] = _md(
        [[r.definition, _n(r.deducted_m), _n(r.net_reserves_m), _n(r.narrow_gap_m),
          _n(r.narrow_conversion_rate)] for r in rng.itertuples()],
        ["Net-reserve definition", "Deducted (USD m)", "Net reserves (USD m)",
         "Narrow gap (USD m)", "Narrow conversion rate (ARS/USD)"],
        ["---"] + ["---:"] * 4)
    blocks["options"] = (
        f"Gap for the narrow goal: **USD {_n(gap)} m**. Purchase pace: BCRA purchases of "
        f"USD {_n(pace['total_m'])} m from {pace['window_start']} to {pace['window_end']} "
        f"(USD {_n(pace['per_month_m'])} m a month), for which the BCRA issued "
        f"ARS {_n(pace['pesos_issued_m'] / 1000)} bn (series 47). Over the same window, operations "
        f"with international organisations changed reserves by USD {_n(pace['intl_organisations_m'])} m.\n\n"
        + _md([[r.option, _n(r.usd_bought_m), _n(r.gap_closed_m), f"{r.share_of_gap_pct:.0f}%", r.requires]
               for r in opts.itertuples()],
              ["Option", "USD bought (m)", "Gap closed (USD m)", "Share of gap", "What it requires"],
              ["---", "---:", "---:", "---:", "---"]))
    blocks["frontier"] = _md(
        [[str(r.months_of_purchases), _n(r.fx_purchases_m), _n(r.treasury_pesos_bn), _n(r.loan_needed_m)]
         for r in frontier.itertuples()],
        ["Months of Treasury-funded purchases", "Purchases (USD m)", "Treasury pesos (ARS bn)",
         "Loan needed (USD m)"], ["---:"] * 4)
    blocks["paths"] = _md(
        [[r.goal, r.path, _n(r.fx_purchases_m) + (f" ({r.months_of_purchases:.1f} months)" if r.fx_purchases_m else ""),
          _n(r.treasury_pesos_bn), _n(r.loans_m), _n(r.bond_m), _n(r.bond_at_path_rate_m),
          _n(r.conversion_rate), f"{r.rate_vs_today_pct:+.0f}%"] for r in combos.itertuples()],
        ["Goal", "Path", "Treasury-funded purchases (USD m)", "Treasury pesos (ARS bn)", "Loans (USD m)",
         "Bond, time deposits at today's rate (USD m)", "Bond at path rate (USD m)",
         "Conversion rate (ARS/USD)", "vs today"],
        ["---", "---"] + ["---:"] * 7)
    return blocks


def write_readme_blocks(readme, blocks):
    text = readme.read_text(encoding="utf-8")
    for name, body in blocks.items():
        pattern = re.compile(rf"(<!-- results:{name} -->\n)(?:.*?\n)?(<!-- /results:{name} -->)", re.S)
        if not pattern.search(text):
            raise ValueError(f"README has no results:{name} block")
        text = pattern.sub(lambda m: m.group(1) + body + "\n" + m.group(2), text)
    readme.write_text(text, encoding="utf-8")


def main(argv=None, root=ROOT):
    argv = sys.argv[1:] if argv is None else argv
    data, results = root / "data", root / "results"
    if "--download" in argv or not (data / "bcra_daily.csv").exists():
        download(data)
    results.mkdir(exist_ok=True)
    frame = load(data)
    day, snap = latest_snapshot(frame)
    deductions = ASSUMPTIONS["net_deductions_musd"]
    gross = float(snap["gross_reserves"])
    net = net_reserves(gross, deductions)
    pace = purchase_pace(frame, day)

    cover = coverage_table(snap, deductions)
    rng = net_reserve_range(snap, deductions)
    gap, opts = options(snap, pace)
    frontier = loan_frontier(snap, pace)
    combos = paths(snap, pace)
    cover.to_csv(results / "coverage.csv", index=False, float_format="%.1f")
    rng.to_csv(results / "net_reserve_range.csv", index=False, float_format="%.1f")
    opts.to_csv(results / "options.csv", index=False, float_format="%.1f")
    frontier.to_csv(results / "loan_frontier.csv", index=False, float_format="%.1f")
    combos.to_csv(results / "paths.csv", index=False, float_format="%.1f")
    summary = {
        "snapshot_date": str(day.date()),
        "data_requested_to": END,
        "data_downloaded": str(date.fromtimestamp((data / "bcra_daily.csv").stat().st_mtime)),
        "fx_wholesale": round(float(snap["fx_wholesale"]), 2),
        "gross_reserves_musd": gross,
        "net_deductions_musd": deductions,
        "illustrative_net_reserves_musd": net,
        "fx_purchases": {k: (round(v, 1) if isinstance(v, float) else v) for k, v in pace.items()},
        "narrow_goal_gap_vs_net_musd": round(gap, 1),
        "assumptions": ASSUMPTIONS,
    }
    (results / "summary.json").write_text(json.dumps(summary, indent=2))

    fig, ax = plt.subplots(figsize=(9, 4.8))
    names = list(cover["aggregate"])
    ax.barh(names, cover["usd_needed_m"] / 1000, color="#1b6ca8", label="Dollars needed at today's rate")
    ax.axvline(gross / 1000, color="#3c9d5d", lw=2, label=f"Gross reserves ({gross / 1000:.1f})")
    ax.axvline(net / 1000, color="#e07b39", lw=2, ls="--",
               label=f"Illustrative net reserves ({net / 1000:.1f})")
    for y, v in enumerate(cover["usd_needed_m"] / 1000):
        ax.text(v + 1, y, f"{v:.1f}", va="center", fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("USD billion")
    ax.set_title(f"Dollars needed to replace each peso aggregate, {day.date()} "
                 f"(ARS {snap['fx_wholesale']:.0f} per USD)", fontsize=10)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    fig.tight_layout()
    fig.savefig(results / "coverage.png", dpi=150)
    plt.close(fig)

    readme = root / "README.md"
    if readme.exists():
        write_readme_blocks(readme, readme_blocks(day, snap, gross, net, pace, cover, rng, gap,
                                                  opts, frontier, combos))

    print(json.dumps(summary, indent=2))
    print("\n== Coverage (ARS bn, USD m, %, ARS per USD)")
    print(cover.round(1).to_string(index=False))
    print("\n== Net-reserve range (USD m)")
    print(rng.round(1).to_string(index=False))
    print(f"\n== Options for the narrow goal (gap USD {gap:,.0f} m)")
    print(opts.round(1).to_string(index=False))
    print("\n== Loan needed by months of Treasury-funded purchases")
    print(frontier.round(1).to_string(index=False))
    print("\n== Paths")
    print(combos.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
