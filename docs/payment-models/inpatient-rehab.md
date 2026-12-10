# Medicare inpatient rehabilitation facility payments, FY 2025

An Original Medicare IRF discharge on January 15, 2025, at provider 013025 produces a **$12,693.64 prospective facility payment component** for a synthetic ten-day admission with an established no-tier CMG 0101 and discharge home. The provider, rate, CMG and wage rows are real. The patient and claim facts are illustrative. The CMS executable independently returned $12,693.64 with no outlier on a synthetic low-charge test claim. [FY 2025 final rule and data tables](https://www.cms.gov/medicare/payment/prospective-payment-systems/inpatient-rehabilitation/rules-related-files/cms-1804-f) · [CMS provider files](https://www.cms.gov/medicare/payment/prospective-payment-systems/provider-specific-data-public-use-text-format)

## What the historical files cover

| Source or rule | Implemented scope |
|---|---|
| FY 2025 final CMG file | All 95 ordinary submitted CMGs at four tiers (380 positive weight/ALOS combinations). Five additional no-tier groups apply to short nontransfer stays and qualifying deaths. Clinical coding, IRF-PAI assignment and coverage require a verified claim record. |
| Corrected geographic tables | 417 positive urban CBSAs and 51 positive rural state areas. Rural states use the two-digit SSA code. Two further state entries have no numerical index. The lookup uses the facility's actual location from its PSF row. |
| October 1, 2025 IRF PSF export | 90,916 historical rows across 4,606 provider numbers. The wrapper selects the unique latest effective row by CCN on or before discharge and requires a current-FY row, a non-waiver full federal payment record and a supported set of indicators. A facility count derived from the entire historical export would overstate the number eligible on any discharge date. |
| National rate and facility adjustments | Full QRP conversion factor $18,907 or reduced $18,539, 74.4% labor share, geographic wage index with provider-level 5% decrease protection where flagged, rural multiplier 1.1490 or eligible rural-to-urban transition 1.0993. Low-income and teaching additions use the distinct MAC-reported ratios. |
| Covered stay | Home, established qualifying transfer destination or death. Below the submitted CMG/tier ALOS, a qualifying transfer retains the submitted CMG and uses days plus one-half. At or above ALOS the short-transfer adjustment ends. Other stays of three days or fewer use 5001. Longer deaths use 5101–5104 by initial impairment group and length. |
| Interruption | One same-IRF return on the departure date or either of the next two calendar dates. The initial assessment controls and days away are subtracted. A later return or a different facility requires separate episode review. Multiple interruptions, noncovered days and mixed claim records require review. |

The amount includes the geographic and rural adjustment plus the separate low-income and teaching amounts. The companion outlier method below adds high-cost claim payment. Patient deductibles and coinsurance, sequestration, pass-throughs, uncovered days, the accepted-assessment claim edit, medical necessity, acute-care hospital payments during an interruption, and the final remittance require additional facts and rules. The model accepts an established qualifying transfer destination under §412.602. It has no predictive grouper or classifier for a proposed discharge destination. [42 CFR part 412, subpart P](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part412-subpartP.pdf) · [CMS Claims Processing Manual §§140.2.3–140.2.5](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R2673CP.pdf)

## A documented rate correction in rural Missouri

CMS traced an FY 2025 wage-index error to omission of the Medicare cost-report wages of hospital **CCN 260163** from the underlying wage data. Restoring those wages changed the Table B rural Missouri index for SSA area 26 from **0.7887 to 0.7941**. The two pinned Table B files differ numerically in that one area. All 417 numerically populated urban indexes agree across the two editions. CMS also corrected the printed intermediate standard amount from $18,592 to $18,952. The final conversion factor used to pay a full-QRP case remained $18,907. [CMS correction, 89 FR 80131–33](https://www.govinfo.gov/content/pkg/FR-2024-10-02/pdf/2024-22497.pdf) · [Corrected tables](https://www.cms.gov/medicare/payment/prospective-payment-systems/inpatient-rehabilitation/rules-related-files/cms-1804-cn)

The Office of the Federal Register filed the public inspection version at 4:15 p.m. on September 27, 2024. The correction applied to FY 2025 discharges beginning October 1 and appeared in the Federal Register on October 2. This project verified the files on December 9, 2026. The registry records the access dates for the inspection and published editions separately. Historical PSF effective dates date the provider factors. The October 2025 export and the retrospective Pricer release have separate access records. An early review cutoff returns unresolved until the required editions are evidenced for that audience. [Public inspection copy with filing stamp](https://public-inspection.federalregister.gov/2024-22497.pdf)

For a synthetic ten-day A0101 home discharge on January 15, 2025 at real rural provider **26T025**, the PSF shows a prior-year wage of 0.7611 and a rural multiplier of 1.1490. The 5% limit leaves both area values as published. Holding all other factors fixed, the old index produces **$13,775.89** and the corrected index **$13,841.57**, a **$65.68** difference in the prospective component. The Lean theorem `rural_missouri_correction_witness` reproduces both amounts. The correction documents a specific source-data error. Identifying an actual affected payment would require a dated adjudication or adjustment record showing which index was used. The inspected materials do not identify such a remittance or count affected claims.

## Run the published-file lookup

From the repository root, with the pinned Lean toolchain on PATH, use an evidence cache containing the SHA-256-addressed files registered in `docs/payment-models/inpatient-rehab.json`. The wrapper verifies the three rate archives, resolves an ordinary submitted CMG and an applicable PSF record and reports their logical CSV record numbers. The archive digest and member name identify the precise rows, including a multiline CMG header. The generic `payment_review.py calculate` entry point accepts conditional numerical inputs. The wrapper supplies those inputs from the official files.

```sh
python3 scripts/inpatient_rehab.py --cache ../payment-evidence \
  --discharge 2025-01-15 --admission 2025-01-05 --as-of 2026-12-09 \
  --audience reviewer --ccn 013025 --cmg 0101 --tier none \
  --disposition home --interruption none --facts-record 2025-01-15/demo \
  --ordinary-facts yes
```

Use `--ordinary-facts yes` only for established Original Medicare IRF PPS coverage, medical eligibility, a verified initial CMG/tier, fully covered IRF days, ordinary payment with timely assessment, and a supported final disposition. The example packet is synthetic. To reproduce the corrected Missouri case, substitute `--ccn 26T025`. To examine one same-facility interruption, use `--interruption same/2025-01-06/2025-01-08`. Unknowns or an unverified return give unresolved results. The record access date must be on or after final discharge and on or before the selected review cutoff.

## Numerical checks

| Case at CCN 013025, CMG 0101, no tier | Priced CMG | FY 2025.0 CMS Java output and Lean component |
|---|---|---:|
| Home after ten days | 0101 | $12,693.64 |
| Qualifying transfer after three days | 0101 | $5,553.46 |
| Home after three days | 5001 | $2,935.64 |
| Non-orthopedic death after sixteen days | 5104 | $40,917.02 |

The independent checks used `/v2/price-claim` in CMS's released Java executable, with `calculationVersion=2025.0`, provider 013025, and covered charges of $100 to avoid an outlier. Tests reproduce these reference values using the published-data lookup and Lean. Run `PAYMENT_EVIDENCE_DIR=../payment-evidence python3 -m unittest discover -s checks -p test_inpatient_rehab.py -v`. Full file digests, implementation version and source pinpoints appear in the registry. [CMS Java source](https://www.cms.gov/files/zip/irf-pricer-2027-0-v2-10-1-java-source-code.zip) · [CMS executable used for validation](https://www.cms.gov/files/zip/irf-pricer-2027-0-v2-10-1-executable-jar.zip)

## High-cost outliers and cost report reconciliation

For the same FY 2025 discharge at CCN 013025, $50,000 of Medicare-allowable covered charges and the facility’s published 0.592 cost-to-charge ratio (CCR) imply $29,600 of costs. The base prospective payment is $12,693.64. The national fixed loss of $12,043 is adjusted for the facility’s wage, rural status, low-income share and teaching factors. The resulting case threshold is $23,628.648642. Applying the 80% marginal rate gives **$4,777.08 of outlier payment**, bringing the gross prospective payment to **$17,470.72**. This is a synthetic claim with verified CMS facility data. [CMS final rule, 89 FR 64308–10](https://www.govinfo.gov/content/pkg/FR-2024-08-06/pdf/2024-16911.pdf#page=34) · [Pub. 100-04, Ch. 3 §140.2.5.5](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R2673CP.pdf)

The published-data command below reads the provider CCR from the same historical PSF row as the facility adjustments. Select the provider basis when the record supports the actual applicable provider ratio. A documented default for a new facility, unavailable accurate CCR data, or a ratio above the 1.50 ceiling uses 0.405 for an urban facility or 0.485 for a rural facility. An approved alternative requires its documented value. Special-payment indicators 1 and 3 suppress the FY 2025 outlier. Indicators 0 and 2 allow it. CMS eliminated the late-transmission reduction for discharges beginning October 1, 2017. Its FY 2025 Pricer still returns legacy status codes for indicators 2 and 3 with a zero-dollar assessment penalty. [Dated assessment and payment checks](irf-assessment.md) The charge, classification, CCR basis and indicator must be supported by the separate dated facts record.

```sh
python3 scripts/inpatient_rehab.py --cache ../payment-evidence \
  --discharge 2025-01-15 --admission 2025-01-05 --as-of 2026-12-09 \
  --ccn 013025 --cmg 0101 --tier none --disposition home --interruption none \
  --facts-record 2025-01-15/demo --ordinary-facts yes --covered-charges-cents 5000000 \
  --ccr-basis provider --outlier-indicator 0
```

The FY 2025 CMS Pricer displays the threshold to two decimal places while retaining six internally. On this case $39,913.26 in charges yields $23,628.65 in costs. The excess over the internal threshold is too small to yield one cent of outlier payment. At $39,913.27 in charges, the outlier is one cent. Both results, the $50,000 example, an indicator-1 case and the alternative CCR examples below were checked directly against the published CMS Java executable with calculation version 2025.0. [Pricer source](https://www.cms.gov/files/zip/irf-pricer-2027-0-v2-10-1-java-source-code.zip) · [Executable](https://www.cms.gov/files/zip/irf-pricer-2027-0-v2-10-1-executable-jar.zip)

### Reprice an approved case

The reconciliation replay independently dates the FY 2025 discharge and the July–September 2025 contractor action. Routine referral requires more than $500,000 in facility-wide outlier payments over the affected cost reporting period and an actual CCR at least 10 percentage points above or below the original period CCR. If the facility had several CCRs, supply its verified day-weighted period ratio for this test and the claim’s original ratio for its initial price. Documented discretionary approval provides another route. The repricing step requires affirmative approval, an eligible paid 11X claim with blank cancellation date, the original value code 17, and a dated report and approval record available to the reviewer. A reopened cost report requires separate review. [CMS manual §140.2.8 and worked examples](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/downloads/R2111CP.pdf#page=48) · [Rev. 13050 §140.2.10](https://www.cms.gov/files/document/r13050cp.pdf)

In the verified arithmetic example the settled ratio increases from 0.592 to 0.692, eligible period payments are $500,000.01 and the original outlier was $4,777.08. Repricing the same charges gives $8,777.08 and a **$4,000 principal credit**. A settled ratio of 0.492 gives a **$4,000 principal debit**. At exactly $500,000 the ordinary referral criterion fails. The calculation leaves the adjustment unresolved pending any documented discretionary approval. An individual claim’s principal is one component of a facility settlement, which also requires the remaining claims and the time-value adjustment. The procedure’s July 1, 2025 effective date, July 7 implementation date and December 9, 2026 project access are recorded separately. [Executable examples](../../checks/payment-cases.json) · [Source registry](inpatient-rehab.json)

```sh
python3 scripts/payment_review.py replay medicare-irf-outlier-reconciliation-fy2025 --as-of 2026-12-09
```
