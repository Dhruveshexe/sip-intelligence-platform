# SIP Intelligence Platform

A small, accurate Streamlit project that studies why SIP closures are
rising in India and what an AMC sales and business-intelligence team
could do about it. Any AMC's sales and business-intelligence team
can use it: load public AMFI data files, pick your AMC, and compare.
It uses public AMFI data only.

> This is not an official product of any AMC. It was not made by
> or for any specific AMC, and it has no access to any company's
> internal data.

## Main question

**Why are SIP closures rising in India (stoppage ratio above 100% in
Oct and Nov 2026), and what should an AMC do about it?**

Short answer from the verified AMFI data (Aug–Nov 2026): the stoppage ratio
crossed 100% mainly because new SIPs slowed — new SIPs fell 25.3%
while total SIP contribution fell only 1.0% and average contribution
per account moved −0.7%. The data shows fewer new SIPs rather than
smaller SIP amounts. Possible reasons for closures are treated as
possible reasons to test, never as proven causes.

## Pages

1. **SIP Health** — latest-month headline cards, new vs closed SIPs
   with stoppage ratio, total contribution, average contribution, and
   3 auto-written "What the data says" sentences.
2. **Peer AMC View** — your AMC (selectable) plus up to 3 peers: AUM
   trend (last 12 periods in the file), market share trend, and net
   flows by category. Shows download steps while the AMC files are
   empty; never shows a peer number that is not in a file.
3. **CRM Enhancement Ideas** — exactly 5 ideas, each tied to a data
   signal, edited in `data/crm_ideas.csv`.
4. **Data Quality & Sources** — every check result, missing values,
   reconciliation, sources with links and dates checked, and limits.
5. **Summary & Download** — main question, 3 findings,
   3 recommendations, Excel download and text summary download.

## How to run

Requires Python 3.11 or newer.

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run app.py
```

The app opens on Page 1 (SIP Health). Use the sidebar to move between
the 5 pages.

## Project structure

```text
sip-intelligence/
  app.py                  Streamlit main file, sidebar navigation
  data/
    sip_monthly.csv       SIP monthly data (Aug–Nov 2026, verified against AMFI)
    amc_flows.csv         AMC net flows template (add AMFI rows)
    amc_aum.csv           AMC AUM template (add AMFI rows)
    crm_ideas.csv         5 CRM ideas (edit here, not in code)
  src/
    loader.py             reads and cleans files from /data
    metrics.py            every formula, in one place
    checks.py             data quality checks
    insights.py           auto-written findings and recommendations
    export.py             Excel and text downloads
  tests/                  tests for formulas, checks, insights, export
  requirements.txt
  README.md
```

## Data rules (read this before trusting any number)

- No number is made up, estimated, or filled in. Missing values show
  **Data not available** on screen and stay blank in downloads.
- Every row carries `source_name`, `source_url`, and `date_checked`.
- Data comes only from files placed in `data/`. The app never scrapes
  websites.
- Peer comparison uses only numbers present in the AMC files.
- The Aug–Nov 2026 SIP rows were verified against AMFI's SIP page
  and monthly notes on 2026-12-19; each row's source columns name
  the AMFI Monthly Note it was checked against. Verify any new row
  the same way before trusting it.

## Where to download each data file

### `data/sip_monthly.csv` — SIP statistics

1. Go to **amfiindia.com** and open AMFI's monthly mutual fund
   industry update / monthly data for the month you need. AMFI also
   publishes SIP trend information in its monthly notes.
2. Record: new SIPs registered, SIPs discontinued/closed or matured,
   outstanding SIP accounts, contributing SIP accounts (where
   published), SIP contribution (Rs crore), and SIP AUM (lakh crore).
3. Keep units exactly as the column names say: accounts in lakh,
   contribution in Rs crore, SIP AUM in lakh crore.
4. Fill the source columns with the AMFI page you used and the date
   you checked it.

### `data/amc_aum.csv` — average AUM by fund house

1. On the AMFI portal (**portal.amfiindia.com**), open the
   **Average AUM – Fund-wise** report and choose the quarter.
2. Use "Average AUM excluding Fund of Funds – Domestic". AMFI reports
   Rs in lakhs, so divide by 100 to get `aum_cr` (Rs crore).
3. One row per AMC per period: month = quarter-end month (for
   example 2026-09), category = Total.
4. Add the Grand Total row as `amc_name = Industry Total`. Without
   it, the share chart honestly labels itself as share of the AUM
   covered by your file, not industry market share.
5. For a monthly trend, repeat across quarters or use AMFI monthly
   AUM reports where available. The chart shows the last 12 periods
   present in the file.

### `data/amc_flows.csv` — net flows by category

1. AMFI's monthly data reports category-wise net inflow/outflow for
   the industry. For those rows use `amc_name = Industry`.
2. For AMC-level category flows, use figures the AMC itself
   publishes (for example in its monthly factsheet) and cite that
   factsheet as the source.
3. Never estimate net flow from the change in AUM: market movement
   also changes AUM, so the estimate would be wrong.
4. Negative `net_flow_cr` means net outflow. Keep the minus sign.

### `data/crm_ideas.csv` — CRM ideas

Edit the 5 rows directly: `idea_name`, `data_signal`,
`how_it_would_work`, `team_benefit`. Keep exactly 5 rows. Update the
numbers in `data_signal` whenever the SIP data is verified or
extended.

## How to add new months

1. Open `data/sip_monthly.csv` in Excel or a text editor.
2. Add one row per new month, in `YYYY-MM` format, for example
   `2026-12`. Leave unknown cells empty.
3. Fill the three source columns for the new row.
4. Save and reload the app. Page 4 checks the new row automatically:
   missing values, duplicate months, negatives, month gaps, and the
   reconciliation check.
5. Year-on-year changes appear automatically once 13 months exist.

The same pattern works for the AMC files: add rows, keep file names
and columns unchanged, reload.

## Formulas (all in `src/metrics.py`, all tested)

- **SIP stoppage ratio (%)** = closed or matured SIPs / new SIPs × 100.
  Above 100% means more SIPs closed than started that month.
- **Net SIP accounts added (lakh)** = new SIPs − closed or matured SIPs.
- **Average contribution per contributing account (Rs)** =
  (SIP contribution in crore × 10,000,000) /
  (contributing accounts in lakh × 100,000).
- **Month-on-month change (%)** = (this month − last month) /
  last month × 100. Stoppage-ratio change is shown in percentage
  points.
- **Year-on-year change (%)** = (this month − same month last year) /
  same month last year × 100. Needs 13 months of data.
- **Market share (%)** = AMC AUM / Industry Total AUM × 100 for the
  same month and category. Without an Industry Total row, the app
  shows share of the file's AUM and labels it as such.
- **Reconciliation check**: new − closed should equal the change in
  outstanding accounts, with a 0.10 lakh rounding allowance.

Every metric on screen has a "How this is calculated" note.

## Data quality checks (`src/checks.py`)

Missing values by column and month, duplicate months, negative
numbers (negative net flows are allowed; negative AUM is an error),
reconciliation, month gaps, source fields on every row, VERIFY
markers, bad dates or links, and the logic check that contributing
accounts cannot exceed outstanding accounts. Results appear on
Page 4 and in the Excel export.

## Downloads (Page 5)

- **Excel** (`sip_intelligence_export.xlsx`): Summary,
  SIP_Monthly_Clean, SIP_Metrics, Formulas, AMC_AUM, AMC_Flows,
  CRM_Ideas, Data_Quality, and Sources sheets.
- **Text summary** (`sip_intelligence_summary.txt`): main question,
  3 findings, 3 recommendations, key numbers, data-quality warnings,
  sources, and limits.

## Limits of this project

- Public data only; no access to company internal data or any CRM.
- SIP counts are plans, not unique investors. One investor can hold
  many SIPs.
- Numbers are only as trustworthy as their source columns: check
  every new row on amfiindia.com before using it.
- The loaded window is short (Aug–Nov 2026), so trends are early
  signals, not long-run proof. Adding history strengthens every claim.
- Peer AMC comparison is only as complete as the AMC files provided.
- Reasons for closures cannot be proven from public counts alone.
  The project labels them as possible reasons to test and proposes
  reason-code capture as the way to test them.

## Tests

```bash
python -m unittest discover -s tests -v
```

Tests cover every formula (including missing-data and zero-division
cases), every data-quality check (including deliberately broken
copies), the auto-written insight sentences, peer market-share rules,
the CRM ideas file, and the Excel/text exports.

## Tech stack

Python 3.11+, Streamlit, pandas, hand-built inline SVG charts, openpyxl. No login system,
no machine-learning model, no web scraping — by design.
