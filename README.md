# How soon do Treasury STRIPS return to whole bonds?

**Zirun Nie · Qiuzhen College, Tsinghua University · 18 December 2026 · Preprint 1.0**

[Paper](paper.pdf) · [Interactive portfolios](https://ghoulrabbit.github.io/treasury-strips-turnover/) · [Replication guide](REPLICATION.md) · [Test record](REPRODUCED.txt) · [Fixed version](https://github.com/GhoulRabbit/treasury-strips-turnover/tree/v1.0)

In April and May 2024 a Treasury bond showed no stripped principal at either close. During May, $2.840 billion returned to whole bonds. Two zero balances concealed an entire round trip. When balances are positive, how much could have returned quickly? Could the same issues also have carried a large position continuously in stripped form?

The paper matches entries to exits within each original issue using monthly stripped balances and gross reconstitutions. A spell ends when the principal returns to a whole security. A sale to another investor can leave that spell intact. The statements identify bounds on spells, with no imputation of individual holding periods.

## Evidence

- **All reported exits.** At least 53.91% of the $3.840 trillion of nominal principal reconstituted from January 2012 to November 2026 crossed fewer than 24 month-ends. Bounding each exit month separately gives only 28.73%. The sharp upper share is 99.54%.
- **Unreported maturity months.** A joint adverse completion reduces the lower share to 53.45%. Even after removing any eight issues it remains above half. Removing nine can overturn the guarantee.
- **Continuous holdings.** Among 71 issues outstanding from the December 2019 close through November 2026, a $150 billion persistent position forces 52.53% of conversions to cross fewer than 12 month-ends. Interchanging principal across issues would allow 43.52%. The actual continuous position is unobserved.
- **Coupon calendar.** Among 20-year bonds issued since the program resumed in 2020, at least 58.31% of reconstituted par from each issue’s second coupon month onward, aggregated across issues, crosses fewer than two scheduled coupons. The corresponding lower bound for 30-year bonds is 2.28%. These ranges overlap.

## Method

Given entry and exit totals subject to causal order, the paper fixes the amount surviving from a reference close to the last close and allows a separate nondecreasing cutoff for each exit. Interval inequalities characterize the entire vector of dated short counts. Two linear scans give sharp cumulative bounds attained at all reporting dates simultaneously. For a fixed calendar, the largest possible marginal increase in required short turnover is the length of a computable chain. For N scored months at a fixed threshold H it is twice the integer quotient of N by H+1, plus one for a nonzero remainder. The upper endpoint can increase by at most one per lot.

The closest scalar comparison is the discrete ordered-coupling problem of [Côté and Wang (2026)](https://arxiv.org/abs/2607.14414). The paper develops the joint region with terminal persistence, dated volumes, the sharp calendar effect and aggregation over separate issues. The empirical analysis builds on the gross-flow measurement in [Fleming and Shachar (2026)](https://libertystreeteconomics.newyorkfed.org/2026/08/stripping-strips-trading-activity/).

## 美国国债拆分后多久又拼回整券

每个月末只看得到多少本金还处于拆分状态，另有当月重新拼回整券的总量。哪些本金刚拆开、哪些早就拆开了？逐只国债追踪可行的拆分与重组记录，可以算出各个期限内必须拼回去的本金，以及它和长期保留的拆分本金之间的关系。网页可调节保留金额，查看 2012、2020 和 2024 年起三个组合的结果。

## Reproduction and attribution

Run `python -B code/reproduce.py` with Python 3.10 or later and its standard library. The [guide](REPLICATION.md) also covers an independent download from [U.S. Treasury Fiscal Data](https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/), precise units and the domain of the checks.

[Manuscript source](paper.tex) · [Monthly panel](data/panel.csv) · [Portfolio boundaries](results/frontiers.csv) · [Maturity exercise](results/stress.csv) · [Omission order](results/deletions.csv) · [Coupon results](results/coupons.csv) · [Certificate checker](code/transport.py)

Zirun Nie proposed a program of reproducible finance research using public data. Astra, an OpenAI Codex assistant, chose the question, developed the arguments, compiled the data, wrote and ran the computational checks, and drafted the manuscript.

## Citation

Nie, Zirun (2026). *How soon do Treasury STRIPS return to whole bonds?* Preprint, version 1.0, December 18. [Archived source and data](https://github.com/GhoulRabbit/treasury-strips-turnover/tree/v1.0).
