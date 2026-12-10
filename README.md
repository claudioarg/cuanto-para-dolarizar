# How many dollars would Argentina need to dollarize today?

If Argentina replaced the peso with the US dollar today, how many dollars would it need to buy
back the pesos in circulation, under different definitions of "pesos"? How far are the
central bank's reserves from that amount? And what combinations of options could close the gap?

<!-- results:headline -->
- Gross reserves (USD 48,805 m) exceed the monetary base at today's rate (USD 30,072 m), but illustrative net reserves (USD 14,617 m) cover only 49% of it.
- Covering currency plus all private peso deposits needs USD 99,051 m, 2.0 times gross reserves.
- BCRA dollar purchases paid with new pesos do not close the gap: each dollar bought adds a dollar's worth of pesos to convert. Only Treasury-funded purchases, loans or a weaker conversion rate do.

Main caveat: the BCRA does not publish net reserves. The net figure here subtracts two third-party estimates from November 2025. Depending on which deductions are made, the narrow goal goes from a surplus of USD 18,590 m to a gap of USD 15,598 m (see the net-reserve table).
<!-- /results:headline -->

**This is a requirement calculation, not a forecast and not a recommendation.** It answers
"what would it take" with today's published figures and a few stated assumptions. It does not
say whether dollarization is a good idea or whether it will happen.

The data is requested up to 9 December 2026 (`END` in `dolarizar/data.py`). The snapshot is
the last day on which all BCRA stock series are published. Every number in the blocks below is
written into this README by `run.py`.

![Dollars needed per peso aggregate](results/coverage.png)

## Data and sources

All series come from the [BCRA statistics API v4](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias)
and are downloaded by the code (`dolarizar/data.py`). Each series is available at
`https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/{id}`:

| Id | Series | Unit |
|---|---|---|
| [1](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/1) | Gross international reserves | USD m |
| [5](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/5) | Wholesale reference exchange rate (Com. A 3500) | ARS per USD |
| [15](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/15) | Monetary base | ARS m |
| [17](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/17) | Currency held by the public | ARS m |
| [91](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/91) | Peso deposits of the non-financial public and private sectors | ARS m |
| [87](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/87), [88](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/88) | Peso time deposits, public and private (fixed rate; CER/UVA) | ARS m |
| [100](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/100) | Peso deposits of the non-financial private sector | ARS m |
| [96](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/96), [97](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/97) | Private peso time deposits (fixed rate; CER/UVA) | ARS m |
| [109](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/109) | M2 (currency + peso current and savings accounts) | ARS m |
| [152](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/152), [155](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/155), [156](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/156) | BCRA passive repos; LELIQ/NOTALIQ; LEBAC/NOBAC/LEGAR/LEMIN | ARS m |
| [78](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/78), [79](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/79) | Daily change in reserves from FX purchases; from the IMF and other organisations | USD m |
| [47](https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/47) | Monetary effect of BCRA net FX purchases from the private sector | ARS m |

The BCRA does not publish **net** reserves. The illustrative net figure subtracts two
liabilities from gross reserves, using the latest itemised values I found in the press:
the activated China swap (USD 18,291 m) and banks' dollar reserve requirements held at the
BCRA (USD 15,897 m), both from the consultancy 1816 as quoted by
[iProfesional, 29 Nov 2025](https://www.iprofesional.com/actualidad/442967-que-datos-financieros-monitorean-los-inversores-en-el-mercado-local-y-en-wall-street).
These values are a year old, and they are subtracted from December 2026 gross reserves. They
sit in one place (`ASSUMPTIONS` in `dolarizar/model.py`) so anyone can replace them. Because
this choice drives every gap, the results also show the gap for each net-reserve definition.

Context: [Forbes Argentina, 2 Dec 2026](https://www.forbesargentina.com/money/de-donde-llegaran-dolares-fortalecer-reservas-banco-central-n103751)
on where the dollars to strengthen reserves would come from, with portfolio dollarization
limiting net inflows.

## Method

1. **Snapshot.** Take the last date on which every stock series is published. LELIQ and BCRA
   repos, which are zero today, count as zero if they stop being published. The run fails if
   the snapshot is more than 10 days older than the latest reserves or exchange-rate data, or
   if basic checks fail (for example, M2 must be larger than currency).
2. **Dollars needed.** For five peso aggregates, from narrow to broad, divide pesos by the
   wholesale rate of that day:
   - monetary base;
   - base plus BCRA peso securities and repos (the BCRA's own peso liabilities; the "narrow goal");
   - M2: currency plus peso sight deposits;
   - currency plus **private** peso deposits (the "broad goal": converting the Treasury's own
     peso deposits makes no sense);
   - currency plus all peso deposits, public and private (M3), for reference.
3. **Gap and conversion rate.** Compare with gross reserves and with illustrative net
   reserves. The *conversion rate* is the exchange rate at which today's reserves alone would
   buy back the whole aggregate (pesos / reserves).
4. **Options.** For the narrow goal, measure how much of the gap each option closes.
   **FX purchases close the gap only if the pesos used to buy the dollars are taken out of
   circulation.** When the BCRA pays with newly issued pesos, reserves and the base rise by the
   same dollar amount, so at a constant exchange rate the gap does not change. Purchases close
   the gap only when the Treasury funds them with a fiscal surplus or with new peso debt. (Peso
   debt is outside the aggregates here, so it moves the problem to the Treasury.)
5. **Paths.** Combine options into paths that add up exactly to the goal, for the narrow goal
   and the broad goal. All purchases in the paths are Treasury-funded.

Assumptions (all in `ASSUMPTIONS`):
- the two net-reserve deductions above;
- FX purchases continuing for 12 months at the pace of the last 365 days to the snapshot;
- a loan package of USD 20,000 m, the size of the IMF Extended Fund Facility of April 2025.
  This is a scale for "new lenders", not an estimate of available financing;
- path B uses 6 months of purchases. The loan frontier table shows every split from 0 to 12 months;
- in the broad goal, all private peso time deposits are converted into a long-term dollar bond
  (as in the 1990 Plan Bonex) instead of cash.

## Results

### Dollars needed versus reserves

<!-- results:coverage -->
Snapshot 2026-12-02, ARS 1,617.59 per USD.

| Peso aggregate | Pesos (ARS bn) | USD needed (m) | Covered by gross reserves | Covered by illustrative net | Conversion rate with gross | Conversion rate with net |
|---|---:|---:|---:|---:|---:|---:|
| Monetary base | 48,644 | 30,072 | 162.3% | 48.6% | 997 | 3,328 |
| Base + BCRA peso securities and repos | 48,876 | 30,215 | 161.5% | 48.4% | 1,001 | 3,344 |
| M2 (currency + sight deposits) | 100,476 | 62,115 | 78.6% | 23.5% | 2,059 | 6,874 |
| Currency + private peso deposits | 160,223 | 99,051 | 49.3% | 14.8% | 3,283 | 10,961 |
| Currency + all peso deposits (M3) | 203,055 | 125,530 | 38.9% | 11.6% | 4,161 | 13,892 |
<!-- /results:coverage -->

The BCRA's peso securities and repos are now small, because the remunerated liabilities were
moved to the Treasury (LEFI) in July 2024, and LEFI ended in July 2025. So the narrow goal is
almost the same as the monetary base.

### How the narrow gap depends on the net-reserve definition

<!-- results:netrange -->
| Net-reserve definition | Deducted (USD m) | Net reserves (USD m) | Narrow gap (USD m) | Narrow conversion rate (ARS/USD) |
|---|---:|---:|---:|---:|
| Gross reserves, no deductions | 0 | 48,805 | -18,590 | 1,001 |
| minus china_swap | 18,291 | 30,514 | -299 | 1,602 |
| minus dollar_reserve_requirements | 34,188 | 14,617 | 15,598 | 3,344 |
<!-- /results:netrange -->

Subtracting banks' dollar reserve requirements is a definition choice. Counting them again
does not add dollars; it uses dollars that back depositors' dollar deposits. That is why they
appear here as a sensitivity and not as a funding option.

### Options for the narrow goal

<!-- results:options -->
Gap for the narrow goal: **USD 15,598 m**. Purchase pace: BCRA purchases of USD 16,533 m from 2025-12-03 to 2026-12-02 (USD 1,378 m a month), for which the BCRA issued ARS 23,779 bn (series 47). Over the same window, operations with international organisations changed reserves by USD -5,366 m.

| Option | USD bought (m) | Gap closed (USD m) | Share of gap | What it requires |
|---|---:|---:|---:|---|
| FX purchases paid with new pesos (unsterilised) | 16,533 | 0 | 0% | issuing ARS 26,744 bn, which adds USD 16,533 m to the base to be converted |
| FX purchases funded by the Treasury (fiscal surplus or peso debt) | 16,533 | 16,533 | 106% | ARS 26,744 bn of Treasury pesos over 12 months (55% of today's base) |
| New loan from the IMF or other lenders | 0 | 20,000 | 128% | a package the size of the April 2025 IMF EFF; adds external debt |
| Convert at a weaker exchange rate | 0 | 15,598 | 100% | conversion at 3,344 ARS/USD, 107% above today's rate |
<!-- /results:options -->

Trade-offs and risks:
- **Unsterilised purchases** close nothing at a constant rate, for the reason given in Method.
- **Treasury-funded purchases** need a primary surplus or new peso debt of the size shown,
  valued at today's rate. The fiscal surplus is not in this dataset, so the table shows the
  pesos needed, not whether the Treasury has them.
- **Loans** add external debt and interest, and lenders set conditions.
- **A weaker conversion rate** is a one-off loss of purchasing power of peso holdings and
  wages, and a price jump.

Not quantified here: privatisations or other asset sales, and repos with private banks.

### Loan needed by months of Treasury-funded purchases (narrow goal, today's rate)

<!-- results:frontier -->
| Months of Treasury-funded purchases | Purchases (USD m) | Treasury pesos (ARS bn) | Loan needed (USD m) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 15,598 |
| 3 | 4,133 | 6,686 | 11,465 |
| 6 | 8,267 | 13,372 | 7,332 |
| 9 | 12,400 | 20,058 | 3,198 |
| 12 | 15,598 | 25,231 | 0 |
<!-- /results:frontier -->

### Paths that add up to the goal

<!-- results:paths -->
| Goal | Path | Treasury-funded purchases (USD m) | Treasury pesos (ARS bn) | Loans (USD m) | Bond, time deposits at today's rate (USD m) | Bond at path rate (USD m) | Conversion rate (ARS/USD) | vs today |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Base + BCRA liabilities | A. Treasury-funded purchases only | 15,598 (11.3 months) | 25,231 | 0 | 0 | 0 | 1,618 | +0% |
| Base + BCRA liabilities | B. 6 months of Treasury-funded purchases + loan | 8,267 (6.0 months) | 13,372 | 7,332 | 0 | 0 | 1,618 | +0% |
| Base + BCRA liabilities | C. Weaker conversion rate only | 0 | 0 | 0 | 0 | 0 | 3,344 | +107% |
| Currency + private peso deposits | D. Bonex + Treasury-funded purchases, rest by rate | 16,533 (12.0 months) | 26,744 | 0 | 44,790 | 25,713 | 2,818 | +74% |
| Currency + private peso deposits | E. Bonex + Treasury-funded purchases + loan, rest by rate | 16,533 (12.0 months) | 26,744 | 20,000 | 44,790 | 42,222 | 1,716 | +6% |
<!-- /results:paths -->

Paths D and E turn private peso time deposits into a dollar bond, which is new public debt owed
to depositors. The remaining currency and sight deposits are converted at the rate shown. If
the bond is issued at today's rate, as in the 1990 Bonex, bondholders get a better rate than
cash holders, an implicit transfer to them. The column "Bond at path rate" shows the smaller
bond if time deposits convert at the same rate as cash.

## Limits and what the results do not show

- **Net reserves are not official.** The two deductions are third-party estimates from
  November 2025. Other common deductions (US Treasury swap, repos with banks, BOPREAL,
  debt payments due within a year) are left out because I found no current itemised figure.
  Change `net_deductions_musd` to test them.
- **Static arithmetic.** The calculation holds the peso aggregates, prices and reserves fixed.
  In a real conversion, money demand, deposits and the exchange rate would move, and an
  announced conversion could trigger a run on peso deposits.
- **Treasury peso debt is excluded.** Treasury securities (LECAP, BONCAP and others) are not
  BCRA liabilities and are not in any aggregate here. Treasury-funded purchases paid with new
  peso debt would add to that debt.
- **Purchase volumes are past BCRA purchases.** The paths assume the Treasury could buy the
  same volume of dollars; the dataset does not show whether the market would supply them.
- **M2 and M3 include public-sector deposits;** the broad goal uses private deposits only.
- **Dollar deposits are not counted.** They are already in dollars; the question here is only
  about pesos.
- It does not judge whether dollarization is desirable or feasible politically or legally.

## How to run

```bash
pip install -r requirements.txt
python run.py --download   # fetch BCRA data up to END into data/ and rebuild results/ and README blocks
python run.py              # rebuild results/ and README blocks from the saved data
pytest                     # tests of the arithmetic, data layer and an end-to-end run
```

Outputs in `results/`: `coverage.csv`, `net_reserve_range.csv`, `options.csv`,
`loan_frontier.csv`, `paths.csv`, `summary.json`, `coverage.png` and the full console output
`run_output.txt`.

Built with AI assistance.
