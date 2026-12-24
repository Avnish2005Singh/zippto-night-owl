# Submission guide

The repository is self-contained and includes the original dataset, reproducible Python analysis, SQL query pack, automated tests and polished reporting outputs.

## Recommended submission

1. **GitHub repository URL** — publish the complete `zippto-night-owl` folder.
2. **Executive PDF** — `reports/Zippto_Executive_Report.pdf`.
3. **Analysis workbook** — `reports/Zippto_Analysis_Workbook.xlsx`.
4. **Answer and query table** — `outputs/answers.md` (the full SQL is linked in `outputs/query_appendix.md`).

If the platform accepts only one upload, submit the repository ZIP. If it accepts a GitHub URL, submit the repository URL and attach the PDF/workbook only if the form has separate fields.

## Before submitting

- Run `python src/analyze.py`.
- Run `python -m unittest discover -s tests -v`.
- Confirm the final output includes all 12 answers and their query references.
- Replace no source values manually; regenerate outputs from the supplied dataset.
- Do not claim that the experiment's order lift proves profit lift. The report explicitly distinguishes usage from unit economics.

## Suggested GitHub repository details

**Repository name:** `zippto-night-owl`

**Description:** End-to-end data analytics case study evaluating late-night grocery delivery profitability, city-level unit economics, customer repeat behaviour and a randomized free-delivery experiment using Python, SQL and statistical analysis.

**Topics:** `data-analysis`, `python`, `pandas`, `sql`, `experimentation`, `unit-economics`, `business-analytics`, `jupyter-notebook`
