# Replicating the monthly STRIPS calculations

## Running the archive

Use CPython 3.10 or later, with assertions enabled. The tested release uses 3.12.14, Windows x64. The computations use only the standard library. No account, access token, external package or optimization service is needed. Work in an unpacked copy of version 1.0. From the release root run

```sh
python -B code/reproduce.py
```

This rebuilds every result in a fresh temporary directory, compares every output byte to the supplied files and runs both independent small-market tests. It uses the archived input tables. A run can take several minutes. To keep a new set of outputs, supply an empty directory to the analysis script instead.

```sh
python -B code/analysis.py my-results
python -B code/check.py
python -B code/timing.py
```

For an upstream check start with an empty cache outside the release. The following command also runs the offline checks.

```sh
python -B code/reproduce.py --upstream ../mspd-cache
```

The optional step makes 18 annual requests to the Treasury API, reuses any annual files already in the specified cache, rebuilds the derived data and compares the three files with the release. It preserves the downloaded JSON in that cache. If Treasury revises a file, use `python -B code/source.py ../mspd-cache ../new-panel` and compare the new annual digests before interpreting the first difference. To study the revision, run the analysis in a separate copy with the new files substituted in its data directory. Keep identifiers and raw JSON in the private cache.

## Treasury inputs

The source is [U.S. Treasury Fiscal Data, Monthly Statement of the Public Debt](https://fiscaldata.treasury.gov/datasets/monthly-statement-public-debt/), Table 5. The Treasury dataset's open-data statement allows copying, adaptation and redistribution for commercial and noncommercial uses. See also the [Bureau of the Fiscal Service open data policy](https://fiscaldata.treasury.gov/data/about-us/901-1%20Open%20Data%20Policy.pdf). All transformations and interpretations here are those of the preprint. We use sequential issue labels in place of security identifiers.

- [Query log](data/sources.csv). The source field labels report thousands of dollars. The file records the exact annual URLs, counts, the maximum distance to the nearest lot, and SHA-256 of the sorted normalized nominal rows per year. Each row in the digest includes the month index, original security identifier, class, maturity month, coupon rate field, principal identifier, maturity date, stripped and whole par, reconstitutions and outstanding par. The exact serialization appears in [source.py](code/source.py). A digest refers to that selected content and survives unrelated changes to API formatting.
- [Principal panel](data/panel.csv). Each row has a sequential issue key beginning with B for a nominal bond or N for a nominal note, the maturity month, the statement month, end-of-month stripped par and gross par reconstituted. Both amounts are counts of **$100 lots**. A billion dollars is 10,000,000 lots. January 2009 is an opening stock observation. Its flow field is set to zero. The range of score dates is January 2012 through November 2026, an inclusive 179 months. The 61,728 records include available earlier history.
- [Maturity boundary](data/boundary.csv). Three additional issues ending in December 2011, identified by a leading J. They enter the January 2012 maturity exercise alone.

The query selects nominal notes and bonds and removes class totals. The underlying security identifier is the second security classification field, checked against a constant principal identifier, coupon and maturity within each series. Each issue has at most one record per month. First appearances after January 2009 must align to within one month with a standard issuance tenor. The source check covers continuous observation until the last close before maturity or November 2026. Whole plus stripped par must equal outstanding par. Implied entries must fit the whole balance carried into the month, or outstanding par for a new issue. All amount fields are parsed as decimal numbers before integer conversion.

## Results and units

All amount columns count lots unless explicitly described as ratios. Dates ending in November 2026 are included. In each file, the threshold is **strict**. An exit in month t from an entry in month i is short for H if t − i < H. Rates are computed from pooled par amounts before rounding. They describe completed spells in stripped form. Sales of a strip need not end a spell.

| File | Interpretation |
| --- | --- |
| [windows.csv](results/windows.csv) | Table 1 and time-window checks. Filter class all and sample full for the main results. Class B or N separates bonds and notes. Active counts issues with positive flow. Local columns optimize each issue-month separately. The leave-one margin is the smallest remaining value of twice the short minimum minus observed exits after one omission. The nyfed window runs from July 2024 through June 2025. |
| [issues.csv](results/issues.csv) | Issue-specific contributions to the full-sample endpoints, by threshold. Zero-flow issues are omitted. |
| [stress.csv](results/stress.csv) | The adverse share is low divided by enlarged_denominator. Missing_late is the additional long volume in Proposition 7. Margin is twice low minus the enlarged denominator. |
| [deletions.csv](results/deletions.csv) | Starting at zero omissions, remove the largest remaining signed contribution to the majority margin. The first nonpositive row for each threshold and completion gives the smallest number of issues required to overturn a strict majority. |
| [cohorts.csv](results/cohorts.csv) | Table 2. D and M give the minimum and maximum continuous positions. Plateau is the first position attaining the upper ceiling. Majority is the first position forcing a short majority, blank when absent. Each sample covers the preceding December close through the last file. |
| [frontiers.csv](results/frontiers.csv) | Coordinates for Figure 1 and five additional portfolios. Core is the total continuous position. Consecutive rows in one portfolio have constant integer slopes. For the plotted coordinates divide core by 10,000,000 and each endpoint by cohort flow, then express that share in percent. |
| [frontiers.json](results/frontiers.json) | The same points with cohort totals, embedded in the [interactive page](index.html) for offline use. Each point lists core, low and high, all in lots. |
| [scenarios.csv](results/scenarios.csv) | Selected positions, including neighboring lots at interior majority crossings. Merged columns erase issue identity deliberately. |
| [coupons.csv](results/coupons.csv) | Table 3. For each tenor and j, sum each numeric amount across issues. Divide low and high by flow. Pre_jth counts exits strictly before the month of the issue's jth coupon. The last column in Table 3 is (low − pre_jth)/(flow − pre_jth) using those sums. |

## What the checks establish

[frontier.py](code/frontier.py) implements both cumulative recurrences, the chain algorithm, integral disaggregation and an earliest-deadline reconstruction. [analysis.py](code/analysis.py) checks the amounts and objective values of the constructed allocations. For each supported price, [transport.py](code/transport.py) sees only supplies, demands, the proposed matching, cutoffs and the objective. It constructs potentials and verifies every available transport arc by integer arithmetic. The aggregate allocation is reconstructed on both sides at each knot and at additional positions. Endpoints can use different histories.

[check.py](code/check.py) instead enumerates origin assignments directly for small ledgers, then compares the entire dated feasibility test, both prefix envelopes, the joint integer region and 500 sums of three regions. It also checks the worst-case construction with fixed and moving cutoffs. [timing.py](code/timing.py) tests both within-month timings of births and exits under all four-month coupon calendars, then exhausts subsets of holdings converted in an unreported maturity month. Neither routine reads the empirical results.

The certificate checks validate solutions for the supplied monthly model. They do not recover omitted transaction dates, required trades in the underlying coupon components or investor identities. Exact equality tests rely on integer par. The histories underlying different maturity or age thresholds need not coincide.

## Manuscript and plot

Compile [paper.tex](paper.tex) with XeLaTeX until the reference labels stabilize. The paper uses Times New Roman and TeX Gyre Termes Math, and the figure is drawn directly in TeX. Opening [index.html](index.html) in a browser works offline with JavaScript enabled. Its initial point is the 2020 cohort at 12 month-ends, with $150 billion kept continuously stripped. Select **First majority** and then **−$100** to see how two results that both round to 50.00% lie on opposite sides of a majority.
