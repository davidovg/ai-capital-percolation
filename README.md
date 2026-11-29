# Percolation in the AI Capital Stack

Code, inputs and derived results for

> Davidov, B. (2026). *Percolation in the AI Capital Stack: Network Fragility and the Market Price of Circular Financing.*
> Vanguard Scientific Instruments in Management, vol. 23. First draft presented at VSIM'26, Ravda, September 2026.

The paper represents the disclosed equity stakes, purchase commitments, project debt and the $105bn Nvidia–OpenAI
guarantee as a weighted directed graph, applies eigenvector centrality, a revenue circularity ratio, DebtRank and a
discrete balance-sheet cascade to it, adds a dryness index from cash-flow statements, tests whether CDS markets price
network position (triple-difference event study), and reports a market-based fire-weather index that was fixed on
7 September 2026, before the October–November 2026 drawdown.

## Layout

| folder | content |
|---|---|
| `src/` | all scripts (Python 3.11; `build_docx_vsim.js` needs Node and the `docx` package) |
| `data/` | the hand-assembled deal graph: `nodes.csv`, `edges.csv` (35 edges, 46% verified against filings), `nodes_fy2025_equity.csv` (the equity inputs of the September draft), `universe_classes.csv` (the 49-name AI complex and its classes) |
| `results/` | derived tables used in the paper (node metrics, cascade curve, crystallisation surface, sensitivity table, event-study estimates and robustness, before/after tables, LPPLS robustness, liquidity table, Merton distance to default, forest density κ) |
| `figures/` | the paper's figures (`*_sep.png` are the September versions shown in Ravda) |
| `paper/` | LaTeX source, bibliography and PDF |
| `slides/` | the conference deck builder and speaker notes |

## Reproducing the results

1. Graph model (no market data needed):
   ```
   python src/ai_capital_percolation.py      # node_table.csv, cascade_curve.csv, crystallisation_map.csv
   python src/make_model_figs.py             # fuel.png, cascade.png, crystal.png
   python src/robustness_update.py           # sens_table.csv (sensitivity), plus parts 2–3 below if market data are present
   ```
2. Market data. The raw Bloomberg and Refinitiv/LSEG series are licensed and are **not** redistributed here.
   `src/download_all_bloomberg.py` (Bloomberg Desktop API, `blpapi`) and `src/download_*_refinitiv.py` (`lseg-data`)
   recreate the `rft_fire/` folder the remaining scripts expect: prices, market capitalisation, CDS curves, fundamentals,
   filed debt schedules, loan prices, the options surface and liquidity fields.
3. Market layers, in order:
   ```
   python src/merton_dd.py            # naive Merton distance to default (Bharath–Shumway) with the KMV barrier
   python src/fire_weather.py         # correlation network κ and S, fire-weather composite, hazard model, LPPLS
   python src/november_update.py      # before/after tables, triple-difference event study with permutation inference
   python src/lenders_update.py       # loan marks, options surface, refinancing wall
   python src/bridge_test.py; python src/bridge_figure.py   # deal-graph vs correlation-graph comparison (QAP)
   python src/make_paper_figs_2x2.py  # the 2×2 paper figures
   ```
4. Paper: `cd paper && pdflatex paper_vsim && bibtex paper_vsim && pdflatex paper_vsim && pdflatex paper_vsim`.
   The journal-format Word file is produced by `src/tex2model.py`, `node src/build_docx_vsim.js` and `python src/fix_math_nor.py paper_vsim.docx` (equations are native Word equation objects).

Dependencies: numpy, pandas, scipy, matplotlib, networkx (Python); docx (Node) for the Word build; blpapi / lseg-data for the downloads.

## Data notes

* Equity in `data/nodes.csv` is total equity from the latest quarterly balance sheet filed before 7 September 2026
  (Nvidia $229bn, Oracle $43bn). The September draft used FY2025 figures (`nodes_fy2025_equity.csv`); the paper's
  sensitivity table reports both.
* Edges flagged `verified = N` are estimates (hyperscaler chip-purchase run-rates, unrated SPV lending) and every number
  derived from them inherits that flag.
* Oracle's quoted CDS did not resolve on the terminal; Bloomberg's DRSK model spread stands in where a continuous series is needed.

Contact: Boyan Davidov, B.Davidov@feb.uni-sofia.bg.
