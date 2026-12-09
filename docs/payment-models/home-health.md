# Original Medicare home health payments in CY 2025

A covered home health period with HIPPS `1FC11` switches from per-visit pricing to a case-mix payment at **four covered visits**. For a synthetic quality-reporting agency serving a beneficiary in Autauga County, Alabama, four skilled nursing visits produce **$1,988.55**. Three such visits produce **$459.01**, or **$569.18** if the first visit qualifies for the initial-period premium. The group weight of 1.0912, threshold of four, and county wage index of 0.8475 are actual CMS rows. No individual claim or agency payment was observed. [CMS PDGM group file](https://www.cms.gov/files/zip/cy-2025-final-hh-pdgm-case-mix-weights-and-lupa-thresholds.zip) · [CMS site wage file](https://www.cms.gov/files/zip/cy-2025-final-hh-pps-wage-index.zip)

## Run the claim

Use the verified archive and the patient's assigned HIPPS. The `fips` field selects the site where services were furnished at the **end** of the period. The statute and annual rule govern prospective payments. CMS CR 13838 selects the CY 2025 rate by the claim statement **Through** date. This implementation reviews only valid periods of one to thirty calendar days with both the From and Through dates in CY 2025. The reviewer cutoff is independent of both dates. [42 USC §1395fff](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partE-sec1395fff.pdf) · [2025 final rule](https://www.govinfo.gov/content/pkg/FR-2024-11-07/pdf/2024-25441.pdf) · [CR 13838](https://www.cms.gov/files/document/r12911cp.pdf)

```sh
python3 scripts/payment_evidence.py ../payment-evidence --method medicare-home-health-pdgm-2025
python3 scripts/home_health.py --cache ../payment-evidence --as-of 2026-12-09 \
  --period-start 2025-05-01 --period-end 2025-05-30 --hipps 1FC11 --fips 01001 \
  --eligibility standard --quality met --visits 0/0/0/0/4/0 \
  --first-visit subsequent --period-class standard --span-days 30
```

The lookup verifies both file hashes, pairs the threshold and weight from the same group row, and returns their CSV line and the final capped county rate. The final group file has 432 HIPPS codes. The end-of-period FIPS selects the published transition code where applicable. Washington County, Alabama uses 50001 and a wage index of 0.7158. Connecticut requires the CY 2025 planning-region FIPS, since an old county may split across new regions. Identical geographic assignments can be supported by multiple rows. Different final rates or area codes, unpriced rows, missing FIPS, and statewide entries without a FIPS require review. [CMS annual wage file](https://www.cms.gov/files/zip/cy-2025-final-hh-pps-wage-index.zip) · [CMS claims manual, chapter 10, §40.2](https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/downloads/clm104c10.pdf)

## Claim facts

| Input | Required evidence |
| --- | --- |
| `eligibility` | Use `standard` for an Original Medicare primary covered period at a participating HHA. The record must establish home-health benefit eligibility, certification and plan of care, billable visits, timely or excused notice of admission, matched OASIS and assigned HIPPS, a neutral HHVBP adjustment, and absence of outlier payment or other payment changes. Use `unknown` or `exception` for other cases. The method does not run the clinical grouper. |
| `quality` | Use `met` or `missed` for the agency's actual CY 2025 Home Health Quality Reporting Program status. HHVBP is a separate agency payment adjustment. `unknown` withholds the amount. |
| `visits` | Whole counts of covered visits in aide/medical social services/occupational therapy/physical therapy/skilled nursing/speech-language pathology order. Exclude remote technology contacts, omitted or noncovered lines, and separately billed items. Zero total visits withholds the amount. |
| `first_visit` | For an initial or only LUPA, use `initial-sn`, `initial-pt`, `initial-ot` or `initial-slp` only when the claim meets the premium conditions. Admission date must match From date, the applicable period must begin the sequence, and the Pricer source-admission B and adjustment-indicator 2 suppressions must be absent. Use the earliest dated qualifying skilled line, with same-date precedence SN, PT, OT, SLP. That discipline must occur in the counts. Use `subsequent` for an established later period and `unknown` for an unresolved classification. A qualifying initial claim with no qualifying skilled line requires review. |
| `period_class` | `standard` means no recognized transfer/readmission adjustment. `transfer` is a qualifying beneficiary-elected transfer to another HHA. `same-hha-readmit` requires a qualifying discharge and new admission within the original 30 days, with a new assessment/certification. A hospital interruption on a continuing plan alone does not establish a partial payment. For a common-ownership transfer apply the §484.235(b)(2) exception, including its geographic-move proviso, before choosing this class. `unknown` withholds the payment. |
| `span_days` | For a qualifying partial payment, count all days from the first billable visit through the last billable visit, inclusive. The span must be positive and fit inside the claim dates. A confirmed partial period must have a valid span even if low utilization ultimately selects the visit branch. A standard period does not use the span. |
| Direct Lean inputs | `weight_10000`, `lupa_threshold` and `wage_10000` are explicit previously verified inputs. Read them through the HIPPS/county lookup to retain the row-level evidence. A raw numeric scenario is conditional on the source values supplied. |

The payment covers ordinary visits and carries zero beneficiary cost sharing. The amount is gross before sequestration. Separate equipment, osteoporosis drugs, disposable negative-pressure wound therapy devices, unadjudicated payer coordination, late notice reductions, outliers and non-neutral HHVBP payment adjustments require their respective rules. [Medicare Benefit Policy Manual, chapter 7, §§20–40 and 60.4](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/bp102c07.pdf) · [42 CFR part 484, §§484.205–.245 and subpart F](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/pdf/CFR-2025-title42-vol5-part484.pdf)

## Rates and arithmetic

| CY 2025 national rate | Quality reporting met | Quality reporting missed |
| --- | ---: | ---: |
| 30-day base | $2,057.35 | $2,017.28 |
| Home health aide | $78.20 | $76.68 |
| Medical social services | $276.85 | $271.46 |
| Occupational therapy | $190.08 | $186.38 |
| Physical therapy | $188.79 | $185.11 |
| Skilled nursing | $172.73 | $169.36 |
| Speech-language pathology | $205.22 | $201.22 |

The Pricer multiplies the base by the group weight and rounds to cents. It multiplies 74.9% of that amount by the wage index, rounds to cents, and adds the separately rounded 25.1% nonlabor amount. Once the threshold is reached, an applicable partial payment uses the first-to-last billable days divided by 30, **rounded to two decimal places before multiplication**. Eleven days pay 0.37 of the group basis. In the Autauga example this gives **$735.76**. A below-threshold claim takes the LUPA branch. [CMS annual instruction, tables 1–4 and 7](https://www.cms.gov/files/document/r12911cp.pdf) · [CMS HHA Pricer, CY 2025 implementation in the v2.6.0 archive](https://www.cms.gov/files/zip/hha-pricer-20251-v250-java-source-code.zip)

For LUPAs the Pricer multiplies each discipline's national rate by its total visits, applies the separately rounded labor/nonlabor adjustment to each discipline total, and sums. For one qualifying first visit it adds the geographically adjusted premium after rounding the incremental national amount. The incremental factors are 0.7200 for SN, 0.6225 for PT, 0.7238 for OT and 0.6696 for SLP. Each regular visit is already in the visit subtotal. [CMS HHA Pricer](https://www.cms.gov/files/zip/hha-pricer-20251-v250-java-source-code.zip) · [Medicare Claims Processing Manual, chapter 10, §§10.1.13–17](https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/downloads/clm104c10.pdf)

## Edition and error history

CMS issued CR 13838 on October 24, 2024. Its cover identifies November 7 as the date the previously sensitive instruction was re-communicated for public posting. The publicly released provider education article links the exact transmittal. CMS lists November 12 as its provider education release date. The payment effective date was January 1, 2025 and the implementation date January 6. The archive records the later date on which this reviewer verified the exact bytes of each source. Without dated proof of earlier access to a particular ZIP, the complete file-backed reviewer packet first clears the recorded cutoff on December 9, 2026. [CMS transmittal 12911](https://www.cms.gov/files/document/r12911cp.pdf) · [Public provider article](https://www.cms.gov/files/document/mm13838-home-health-prospective-payment-system-cy-2025-rate-update.pdf) · [CMS release record](https://www.cms.gov/medicare/regulations-guidance/transmittals/2024-transmittals/r12911cp)

On December 20, 2024 CMS published a correction effective January 1, 2025. It identified erroneous column headings in Tables 7–8, low-comorbidity subgroups/descriptions and a note in Table 9, and quality-measure years. The notice corroborates errors in the November 7 publication. The date of their introduction during drafting and any effects on paid claims remain unestablished. This method starts with the final assigned HIPPS and pairs its payment weight and threshold in the final CMS file. [CMS correction, 89 FR 104064](https://www.govinfo.gov/content/pkg/FR-2024-12-20/pdf/2024-30169.pdf)

## High-cost outliers

The outlier method derives the base payment and the add-on from the same covered visits. For the Autauga example, four skilled nursing visits of four hours each (64 covered 15-minute units) have an imputed cost of **$3,278.37**. The $1,988.55 group payment plus the $637.82 fixed loss yields a **$2,626.37 threshold**. Eighty percent of the $652.00 excess is **$521.60**. With exactly that much room under the agency cap, gross payment is **$2,510.15**. With one cent less room, the outlier is withheld in full and gross payment is $1,988.55. Later contractor reconciliation can change the amount. [42 CFR §484.240(b)–(d)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/pdf/CFR-2025-title42-vol5-part484.pdf) · [CY 2025 update and Table 5](https://www.cms.gov/files/document/r12911cp.pdf#page=10) · [Claims Processing Manual, ch. 10 §10.1.21](https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/downloads/clm104c10.pdf)

```sh
python3 scripts/home_health.py --method medicare-home-health-outlier-2025 \
  --cache ../payment-evidence --as-of 2026-12-09 \
  --period-start 2025-05-01 --period-end 2025-05-30 --hipps 1FC11 --fips 01001 \
  --eligibility verified --quality met --first-visit subsequent --period-class standard --span-days 30 \
  --visit-lines 2025-05-01/sn/16,2025-05-05/sn/16,2025-05-12/sn/16,2025-05-19/sn/16 \
  --claim-record 2025-06-01/example-hh --agency-record 2025-06-01/example-ledger \
  --prior-payments 1000000 --prior-outliers 47840
```

Each row represents one distinct covered visit, with its date, discipline and adjudicated 15-minute units. The method counts visits to determine the LUPA branch. It groups units by actual service date and retains at most 32 units per day across all disciplines. For a day over the limit, it retains the highest-cost disciplines first. The CY 2025 order for either quality schedule is medical social services, speech, physical therapy, occupational therapy, skilled nursing, then aide. It totals the retained units by discipline before wage adjustment. Rate table 5 in CR 13838 has a CY 2024 caption, but its column headings, controlling update text and the official Pricer unit table give CY 2025 rates. The fixed loss uses 35% of the national base for the agency's quality status, rounded to cents and geographically adjusted. Partial periods use the prorated case payment in the threshold and retain the full wage-adjusted fixed loss. LUPAs receive no outlier. [Annual final rule, 89 FR 88428–30](https://www.govinfo.gov/content/pkg/FR-2024-11-07/pdf/2024-25441.pdf#page=75) · [CR 13838](https://www.cms.gov/files/document/r12911cp.pdf) · [CMS Pricer release and unit rates](https://www.cms.gov/files/zip/hha-pricer-20251-v250-java-source-code.zip)

For this method, `eligibility=verified` requires the covered Original Medicare, HHA, HIPPS, certification, notice and neutral-adjustment facts above, with outlier eligibility evaluated from the visits. The claim record must be available by the review cutoff and include the entire closed period. Use the agency's own prior HH PPS and outlier payment fields in cents for the claim's processing event. An unavailable snapshot leaves the calculated outlier visible and the payable amount unresolved. The CMS executable skips its cap test when either prior field is zero. If this would pay a positive outlier beyond the apparent room, the model requires further agency evidence. A missing snapshot cannot affect an already-zero outlier. The national 2.5% target and subsequent quarterly agency reconciliation are distinct from the initial claim's 10% agency check. [Claims Processing Manual, ch. 10 §10.1.21](https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/downloads/clm104c10.pdf) · [Statutory limits](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partE-sec1395fff.pdf)

Five synthetic cases were sent to the official HHA Pricer executable 2.6.0, calculation version 2025.1. It returned $2,510.15 and $1,988.55 for the two cap outcomes above, $2,461.55 for an agency missing required quality reporting with sufficient cap room, $2,363.00 for a 19-day partial period with sufficient room, and $2,865.48 for 32 retained medical-social units plus 32 skilled-nursing units with sufficient room. The mixed-discipline case supplies Pricer with the capped units the contractor would pass after the daily limit. These are comparisons to released software. Confirmation of any agency's actual payment requires its remittance and cap history. [Official executable](https://www.cms.gov/files/zip/hha-pricer-2026-0-v2-6-0-executable-jar.zip) · [Regression tests](../../checks/test_home_health_outliers.py)

### A reversed subtraction in the benefit manual

The narrative in Benefit Policy Manual §10.8 explains that payment depends on costs above the threshold. Its numbered step 4 reverses the subtraction. Applying that step literally to the four nursing visits gives a **negative $652.00 difference**. Section 484.240(c), the manual narrative and the CMS Pricer use the **positive $652.00 excess**, yielding the $521.60 calculated outlier. The numbered instruction conflicts with the released software. The records reviewed here establish neither an erroneous claim nor the first date an author introduced the wording. [Benefit Policy Manual, ch. 7 §10.8](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/bp102c07.pdf#page=13) · [Regulation](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/xhtml/CFR-2025-title42-vol5-part484.html) · [Lean sign comparison](../../Rules/HomeHealth.lean)

| Earliest and subsequent verified records | Effective date on the revised instruction | Where the wording appears |
|---|---|---|
| December 17, 2001 HHA Manual transmittal 298 | January 22, 2002 | §201.10, 60-day episode and per-visit cost. CMS calls this a clarification of existing policy. [PDF p. 16](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/downloads/R298HHA.pdf#page=16) |
| February 16, 2011 Benefit Policy transmittal 139 | January 1, 2011 | Ch. 7 §10.9 retains the subtraction direction. [PDF p. 9](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/R139BP.pdf#page=9) |
| February 24, 2017 Benefit Policy transmittal 233 | January 1, 2017 | Ch. 7 §10.9 changes to per-unit costing and retains the direction. [PDF p. 8](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/2017downloads/r233bp.pdf#page=8) |
| January 10, 2020 Benefit Policy transmittal 265 | January 1, 2020 | Ch. 7 §10.8 applies the direction to 30-day periods. [PDF p. 13](https://www.cms.gov/files/document/r265bp.pdf#page=13) |

The project verified each historical transmittal on December 9, 2026. Its issue and effective dates do not imply project access on those dates. The four transmittals are available through `payment_review.py corroboration medicare-home-health-outlier-2025 --as-of 2026-12-09`.
