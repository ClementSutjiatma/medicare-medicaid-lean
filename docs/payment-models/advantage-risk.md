# Medicare Advantage risk adjustment and local basic monthly payment in 2025

For an ordinary community continuing enrollee, CMS divided the 2020 CMS-HCC raw score by **1.153** and the 2024 model score by **1.045**. The older model contributed **33%** and the newer model **67%**. CMS reduced the resulting score by **5.90%** for the MA coding-pattern adjustment. These rates apply to calendar-year 2025 payment months. CMS published the final policy on April 1, 2024. [Final announcement, pp. 4–5 and attachment III §§ J–N](https://www.cms.gov/files/document/2025-announcement.pdf) · [Normalization calculation, p. 58](https://www.cms.gov/files/document/advancenoticeofmethodologicalchangesforcalendaryear2025january312024508g.pdf#page=58)

```text
factor = 0.941 × (0.33 × raw2020 / 1.153 + 0.67 × raw2024 / 1.045)
```

The `ma-partc-risk-2025` method takes both raw, unnormalized scores for the payment month, appropriate risk-score run and community segment. The input classification confirms continuing-enrollee status, no ESRD dialysis/transplant/post-graft status, no PACE enrollment and no additional frailty factor. Institutional, new-enrollee, frailty, unknown and other population flags return review outcomes. A missing raw score also requires review. The CLI accepts nonnegative decimal scores to four places, enough to represent the three-place demographic coefficients, and returns an exact fraction. A caller with higher precision must preserve the original scores outside this input format. [SSA §1853(a)(1)(C)](https://www.govinfo.gov/content/pkg/USCODE-2023-title42/pdf/USCODE-2023-title42-chap7-subchapXVIII-partC-sec1395w-23.pdf) · [CMS implementation memo, p. 3](https://www.cms.gov/files/document/2025hpmsmemorisk-scoresforpartcandesrdbidding508g.pdf-0#page=3)

## Coefficient example

Consider a hypothetical July 2025 payment month for a non-dual, community continuing woman in the aged segment, age 70–74, originally entitled through age, with no further applicable model indicators. In the CMS 2025 midyear/final distribution, the row `CNA_F70_74` gives **0.386** in `C2419P1M.csv` (V24) and **0.395** in `C2824T2N.csv` (V28). With those model scores, the adjusted factor is **8,247,931,811 / 24,097,700,000**, approximately **0.3422704993**. No individual patient record, actual diagnosis submission or paid plan-month record enters the example. A separate arithmetic control supplies raw scores of 1.153 and 1.045. Both normalized scores equal one, so the resulting factor is exactly **0.941**. [CMS 2025 midyear/final model software](https://www.cms.gov/files/zip/2025-midyear/final-model-software.zip)

## Payment to the MA organization

The `ma-local-basic-payment-2025` method covers a single-county local plan's monthly original FFS benefits. The plan inputs are the approved, unadjusted monthly non-drug bid and benchmark, the approved monthly rebate and the portion of that rebate allocated to the Part B premium. The `single-county-standard` classification affirms a comparison risk factor of 1.0, no intra-area payment variation, no additional government premium adjustment, and an ordinary local-plan payment without MSA, religious fraternal benefit, EGWP, hospice, MSP or other special payment status. [42 CFR 422.304(a)–(c)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol3/pdf/CFR-2024-title42-vol3-sec422-304.pdf) · [42 CFR 422.308(c)–(e)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol3/pdf/CFR-2024-title42-vol3-sec422-308.pdf)

| Bid comparison | Exact monthly component |
| --- | --- |
| Below benchmark | Approved bid × individual risk factor + approved rebate − Part B premium credit |
| Equal to benchmark | Benchmark × individual risk factor, with zero rebate and credit |
| Above benchmark | Further review of the applicable beneficiary premium and payment adjustment |

An approved rebate may use the separate `ma-local-rebate` method where its own source window and inputs apply. The monthly payment branch takes that approved amount as evidence. It rejects a rebate above savings or a credit above rebate. At a $1,000 bid and benchmark, with the unit-normalization control, CMS's monthly basic component is exactly **$941**. At a $900 bid, $1,000 benchmark, $50 approved rebate and $20 Part B credit, the component is **$846.90 + $30 = $876.90**. All plan dollar amounts in these examples are illustrative. The output is rational cents before cash rounding, sequestration, separate Part D subsidies and subsequent reconciliation. The recipient is the MA organization. [42 CFR 422.304(a)(1)–(3)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol3/pdf/CFR-2024-title42-vol3-sec422-304.pdf)

## Replay and dates

```sh
python3 scripts/payment_review.py replay ma-partc-risk-2025 --as-of 2026-12-09
python3 scripts/payment_review.py replay ma-local-basic-payment-2025 --as-of 2026-12-09
python3 scripts/payment_review.py review ma-partc-risk-2025 --event payment=2025-07-01 --as-of 2025-07-01 --audience public
python3 scripts/payment_evidence.py ../payment-evidence --offline --method ma-local-basic-payment-2025
```

The 2023 U.S. Code edition and 2024 CFR edition were publicly deposited before July 2025. GovInfo's deposit dates and CMS's release dates are recorded separately from their coverage. Subsequent statutory and regulatory reprints, an HPMS bidding memorandum and CMS's implementation tables provide optional validation. The precise earlier public release date of the downloaded midyear/final coefficient archive remains unverified. The packet first records this reviewer's access on December 9, 2026. A 2025 public-source review can apply the published method to independently supplied scores, while a 2025 reviewer-specific query lacks evidence of this reviewer's access. [Source editions, pins and SHA-256 digests](advantage-risk.json)
