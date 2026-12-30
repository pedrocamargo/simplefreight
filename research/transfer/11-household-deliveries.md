# Household delivery demand: transferable models and levels

Compiled 2026-12-29. [read] = source opened and seen; [extract] = search result only.

## Recommendation

Transfer the household zero-inflated negative binomial (ZINB) of Saphores and Xu, 2017 US NHTS, and recalibrate both
constants to local levels. It is at household level, uses variables a synthetic population mostly has, takes income
as quintiles (so local quintiles can be used) and is published under CC BY 4.0.

## 1. Functional forms

| Study | Form | Dependent variable |
|---|---|---|
| Saphores and Xu 2021 [read] | ZINB (logit "never buys" + NB count) | per household, last 30 days |
| Ha 2025 [read, as reproduced] | ZINB | per person, last 30 days, NHTS 2009/2017/2022 |
| de Bok et al. 2022, Netherlands [read] | ordered logit, 9 classes | parcels per person, last 3 months |
| Liu et al. 2022, Toronto [read] | ordered probit, 1 to 5+; also machine learning | per household per week |
| Figliozzi 2026, Oregon [read] | negative binomial (NB); logit by product | per week |
| POLARIS, Chicago [extract] | hurdle ordered probit: takes part, then delivery/shopping ratio | household |
| Fabusuyi et al. 2020 [extract] | NB with empirical Bayes, NHTS | household, last month |

- Zero shares justify two parts: 57.8% of US households had none in 30 days in 2009, 31.3% in 2017 [read].
- Toronto reports that ordered probit reproduced the aggregate distribution while machine learning did not [extract].
- No paper read compares ZINB, hurdle, NB and ordered forms on fit. Which fits best is not established.
- Joint with shopping: no coefficients obtained.

## 2. Coefficients

### A. Recommended: ZINB, household, US

Source: Saphores, J.-D. and Xu, L., *Research in Transportation Economics* 87 (2021) 100864, Table 3 [read]
([PDF](https://escholarship.org/content/qt78g4079g/qt78g4079g.pdf)). Licence CC BY 4.0 [read].
Dependent: deliveries from online shopping to the household in the past 30 days, truncated at 60.
N = 123,148 (2017), 134,371 (2009). Robust errors; the table gives no standard errors or t values, only
stars: * p<0.05, ** p<0.01, *** p<0.001.

`E[n] = (1 - p0) * exp(x'b)`, `p0 = 1 / (1 + exp(-x'g))`. In the zero part g, positive means never buys.

| Variable | b count 2017 | g zero 2017 | b count 2009 | g zero 2009 |
|---|---|---|---|---|
| Constant | 1.324*** | -1.689*** | 0.418*** | 0.301** |
| 1 adult, no children (base: 2+ adults with children) | -0.368*** | 0.304** | -0.069 | 0.304*** |
| 2+ adults, no children | -0.012 | 0.157 | 0.035 | 0.259*** |
| 1 adult with children | -0.204*** | -0.14 | -0.094* | -0.223* |
| 1 retired adult, no children | -0.465*** | 0.506*** | -0.084 | 0.677*** |
| 2+ retired adults, no children | -0.006 | -0.305** | -0.002 | 0.041 |
| Members under 18 (count) | 0.039*** | 0.120*** | 0.032*** | -0.049 |
| Women 18+ (count) | 0.051*** | -0.427*** | -0.005 | -0.167*** |
| Adults born after 1997 (count) | 0.154*** | -0.185* | - | - |
| Adults born 1981-96 | 0.239*** | -0.340*** | 0.268*** | -0.820*** |
| Adults born 1965-80 | 0.155*** | -0.006 | 0.338*** | -0.792*** |
| Adults born 1946-64 | 0.033** | 0.371*** | 0.268*** | -0.544*** |
| Adults born before 1946 | -0.148*** | 1.028*** | 0.133*** | 0.092* |
| Income quintile 1 (base: 3) | -0.189*** | 1.391*** | -0.112*** | 1.083*** |
| Quintile 2 | -0.124*** | 0.622*** | -0.091*** | 0.506*** |
| Quintile 4 | 0.155*** | -0.586*** | 0.116*** | -0.420*** |
| Quintile 5 | 0.407*** | -1.721*** | 0.330*** | -1.084*** |
| Full-time workers (count) | -0.005 | -0.211*** | -0.049*** | -0.147*** |
| Part-time workers (count) | 0.011 | -0.361*** | -0.022 | -0.275*** |
| Highest education below high school (base: some college) | -0.304*** | 1.544*** | -0.108 | 1.923*** |
| High school | -0.168*** | 0.773*** | -0.142*** | 0.728*** |
| Bachelor's | 0.103*** | -0.490*** | 0.114*** | -0.471*** |
| Graduate | 0.172*** | -0.780*** | 0.228*** | -0.764*** |
| Members with a mobility-limiting condition (count) | 0.109*** | -0.078** | 0.086*** | 0.233*** |
| Owns dwelling | 0.000 | -0.084* | -0.008 | -0.114** |
| Vehicles per adult | 0.048*** | -0.258*** | 0.101*** | -0.177*** |
| Tract below 300 people/sq mile (116/km2) | 0.031*** | 0.133*** | -0.002 | 0.145*** |
| Tract above 7,000/sq mile (2,700/km2) | 0.054*** | -0.005 | -0.009 | -0.081* |
| Metro area with heavy rail | 0.084*** | -0.279*** | 0.084*** | -0.108** |
| ln(alpha), NB dispersion | -0.217*** | | 0.134*** | |

US race, Hispanic and born-abroad terms: set to zero.

Check (my calculation, 2017, one vehicle per adult, owner, middle density, no rail): two adults born 1981-96, one a
woman, one child, both full time, bachelor's, quintile 3 gives 7.5 per 30 days; a woman born before 1946, retired,
alone, high school, quintile 1 gives 0.35. The sample mean is 4.7.

Transfer notes (judgement): generation terms are cohorts, so for another year decide whether to apply them by birth
year or by age; "never uses internet but receives deliveries" households were excluded in estimation.

### B. Alternative for the recent level: ZINB, person, NHTS 2022

Ha, J. (2025), *Transport Policy* 168, 15-26, read only as Table 14.2 of
[Figliozzi 2026](https://rosap.ntl.bts.gov/view/dot/89547/dot_89547_DS1.pdf) [read]. N = 14,423 persons, pseudo
R2 0.027; * p<0.01; no standard errors. ZI part first, then NB: constant 0.399*, 1.731*; age -0.005*, -0.006*;
female -0.573*, 0.146*; bachelor's+ -1.157*, 0.076*; driver -1.076, 0.084; Black 0.503*, -0.083*; Asian 0.772*,
-0.112*; other race 0.595*, -0.23*; middle income -0.208*, 0.208*; high income -0.138, 0.375* (base low); not a
worker 0.598*, -0.029; works from home -1.028*, 0.151* (base worker who never does); metro under 1 million
-0.292*, -0.030; over 1 million no rail -0.464*, 0.047; with rail -0.412*, 0.085; alpha 0.808*.
Income limits not given. Check the original article before use.

### C. Age and income only: ordered logit, person, Netherlands

de Bok, Eggers, Thoen, de Jong, [TRA 2022 poster](https://repository.tudelft.nl/file/File_f750aad6-1dc3-4d84-b9a8-09475790db22)
[read]; Mobility Panel Netherlands 2017, N = 6,745; non-grocery parcels in 3 months. No open licence.
Thresholds 0|1|2|3|4|5-9|10-14|15-19|20+: -1.487, -0.872, -0.33, 0.136, 0.516, 2.189, 3.298, 4.362.
`P(n <= class k) = logistic(threshold_k - x'b)`. Income under EUR 40k -0.23, 67k+ 0.355; age 12-24 -0.586,
40-49 -0.285, 50-59 -0.957, 60-69 -1.347, 70-79 -1.736, 80+ -2.417 (base 25-39); male -0.105 (p=0.032; all others
p<0.001). No t values given.

### D. Income only (my derivation from A, not a published model)

Household rate = local mean x factor by income quintile: **0.40, 0.64, 0.91, 1.23, 1.82** (Q1 to Q5).
Method: table A 2017 income terms applied to a reference household with p0 = 0.30 and count mean 5, then scaled to
average 1. Correlation of income with education and cars is ignored, so true gradients are likely steeper.

## 3. Variables

- Income: positive everywhere [read: A, B, C, Toronto, Oregon].
- Age: falls at older ages [read: C, Oregon, Toronto]; peak 25-44.
- Education: positive [read: A, B]. Women: more [read: A, B, C, Toronto].
- Household size and children: positive but small; lone adults lower [read: A, Oregon].
- Cars or driver: positive in A and B; share of licensed drivers negative in Toronto (small sample) [read].
- Work from home: more participation; count effect small or gone after 2017 [read: B].
- Density and rail: small; urbanisation not significant for Dutch non-grocery parcels [read: A, C].
- Dwelling: apartment negative in Toronto (t -1.90); ownership near zero in A [read].
- Access to shops: visiting supermarkets lowers weekly deliveries (Oregon NB, -0.429, SE 0.095) [read]. No
  transferable distance-to-shops coefficient found.

**Groceries, meals, services.** US 2017 time use: 59 of 10,223 persons (0.57%) bought groceries online on the diary
day [read: A]; Saphores has a logit for it (Table 4). Meals and home services: no estimated frequency model obtained.

## 4. Levels

| Where | Year | Level | Source |
|---|---|---|---|
| US | 2009 | 2.1 per household per 30 days (25/yr) | A [read] |
| US | 2017 | 4.7 per household per 30 days (57/yr); 2.5 per person | A, NHTS [read] |
| US | 2022 | 5.4 per person per 30 days | NHTS [read] |
| US | 2019, 2020 | 45, 61 parcels per person per year | Pitney Bowes [read] |
| Australia | 2019, 2020 | 37, 40 parcels per person per year (934m, 1bn) | Pitney Bowes [read] |
| Australia | 2021-22 | over 500m parcels, Australia Post only | government paper [extract] |
| Brazil | 2012 | 66.7m online orders | Ebit [read] |
| Brazil | 2019, 2020 | 4, 6 parcels per person per year (0.85bn, 1.2bn) | Pitney Bowes [read] |
| Brazil | 2023 | about 395m orders | ABComm [extract] |
| Brazil | 2024 | 414.9m orders, 91.3m online buyers | [ABComm][abc] [read] |

Brazil per household (my calculation): about 5.3 orders per year in 2024 (78.3m households [extract]); about 1.1
in 2012 (assumes about 62m households, not verified). Pitney Bowes counts all parcels, including business ones, and
gives about twice the ABComm orders in 2019-2020, so the two are not interchangeable. Against 57 per US household
in 2017, a Brazilian application needs both constants recalibrated, not only a scale factor.

[Pitney Bowes index, 2021](https://www.pitneybowes.com/content/dam/pitneybowes/us/en/shipping-index/parcel-shipping-index-ebook.pdf),
[Ebit 2012][ebit].

[abc]: https://www.ecommercebrasil.com.br/noticias/e-commerce-resultados-2024-brasil-abcomm
[ebit]: https://www.ecommercebrasil.com.br/noticias/confira-os-numeros-do-e-commerce-brasileiro-na-27a-edicao-do-relatorio-webshoppers

**Delivery operations** (all [extract] unless said):

- Australia delivery choice: home 79%, locker 11%, parcel shop 4% ([DHL 2024](https://www.dhl.com/content/dam/dhl/local/global/dhl-ecommerce/documents/pdf/g0-ecs-insights-delivery-and-returns-report.pdf), survey preference).
- First-attempt success: Germany 94.9% (2022), Belgium 93.2%, France almost 91%, UK 93.7%, US 97.2%
  ([trade press](https://www.parcelandpostaltechnologyinternational.com/analysis/insight-european-e-commerce-logistics-market-report-2023.html),
  [roundup](https://smartroutes.io/blogs/delivery-success-rates-key-stats-for-retail-and-ecommerce/)).
- London West End, 25 rounds: 126 parcels, 72 addresses, 37 van stops per round, 8.1 minutes per stop
  ([Allen et al.](https://discovery.ucl.ac.uk/id/eprint/10068267/)); about 3.4 parcels per stop (my calculation).
  A dense central area.
- US Amazon routing data: mostly 120-180 stops per route
  ([arXiv](https://arxiv.org/pdf/2301.03802)).

## 5. Not established

- Any delivery frequency model estimated in Brazil, Latin America or Australia (searching was brief).
- Grocery, meal and home-service frequency coefficients; German (logiTopp) and French (Gardrat) parameters.
- Standard errors for A and B; POLARIS coefficients (slide extracts only).
- Australian and Brazilian household levels for 2012 measured directly; Australia 2012 at all.
- Home against business share of parcels; Brazilian lockers, failure rate, parcels per stop and per van.

Licences: A is CC BY 4.0. No open licence was seen for the others; citing coefficients is
usual, but check before copying tables into a distributed package.
