# Medicare outpatient dialysis payment in 2025

For one full outpatient hemodialysis treatment, Original Medicare starts with **$273.82**, adjusts **55.2%** of that rate by the facility's wage index, and adds the **44.8%** nonlabor portion. It applies the adult patient and facility adjustments to the result. It then adds the **post-TDAPA** payment for drugs that have left the transitional drug add-on period. This addition applies to every treatment in the model, whether or not the patient received those specific drugs. [CY 2025 final rule](https://www.govinfo.gov/content/pkg/FR-2024-11-12/pdf/2024-25486.pdf#page=48) · [Corrected annual implementation instruction](https://www.cms.gov/files/document/r13245bp.pdf#page=7)

## Facility and patient inputs

The facility lookup reads the final **capped** 2025 wage index for the six-digit CMS Certification Number in the ESRD section of Addendum B. The file contains 7,718 distinct facility IDs. The facility must have the same payment location and applicable wage assignment on the service date. A relocation, special wage override, missing provider row or unknown location requires separate review. The projected payment columns do not establish that a particular treatment was paid or that a facility's low-volume request was approved. [Final facility-level Addendum B](https://www.cms.gov/files/zip/addendum-b-cms-1805-f-cy-2025-esrd-pps-aki-final-rule-facility-level-impact-file.zip)

| Adjustment | 2025 factor or rule |
| --- | --- |
| Age in the claim-through month | 18–44: 1.257, 45–59: 1.068, 60–69: 1.070, 70–79: 1.000, 80 and older: 1.109 |
| Body surface area (BSA) | 1.032 raised to the power (BSA − 1.90) / 0.1, with BSA in square metres and the multiplier rounded to four places |
| Low body mass index (BMI) | Below 18.5: 1.017. Otherwise 1.000 |
| Onset | 1.327 for the recognized first 120-day period. The onset branch suppresses the comorbidity multiplier |
| Qualified comorbidity after onset | GI tract bleeding: 1.082, pericarditis: 1.040, myelodysplastic syndrome: 1.095, sickle cell anemia: 1.192. Use the single highest applicable CMS-qualified factor |
| MAC-approved low-volume tier | Fewer than 3,000 treatments: 1.289. From 3,000 through 3,999: 1.183. Other qualifying standard treatments: 1.000 |
| Facility location | Rural: 1.008. Formerly rural facilities qualifying for the 2025 urban phase-out: 1.0053. Ordinary urban: 1.000 |

The date of birth determines age from the first day of the birthday month. For onset, use the documented start of regular chronic dialysis and the Medicare payable period. Comorbidity classification includes the applicable coding and duration requirements. A clinical history alone cannot establish the payer's category. The low-volume class requires CMS/MAC eligibility and the approved tier for the payment year. The tier uses the facility's relevant prior cost-reporting periods and applicable exceptions. [CMS patient-level rules](https://www.cms.gov/medicare/payment/prospective-payment-systems/end-stage-renal-disease-esrd/esrd-pps-patient-level-adjustments) · [Final year-specific facility rules](https://www.cms.gov/files/document/r13245bp.pdf) · [2025 branches in the official Pricer source](https://www.cms.gov/files/zip/esrd-pricer-2026-1-v2-11-1-java-source-code.zip)

For measured inputs the helper computes BSA from height in centimetres and weight in kilograms using the Du Bois formula. The Pricer retains four decimal places of BSA. It truncates the weight-to-squared-centimetres quotient to five decimals before converting to BMI, leaving one decimal place of BMI. The Lean treatment method accepts the established BSA factor as a four-place scaled integer and BMI in tenths. Each wage-adjusted labor and nonlabor component is rounded to cents with ties down. The adjusted base uses four decimals of a dollar. The post-TDAPA amount uses patient case mix truncated to four places, independently of the geographic, rural and volume factors. The total is rounded to four decimals of a dollar. [CMS Pricer source, ESRD application](https://www.cms.gov/files/zip/esrd-pricer-2026-1-v2-11-1-java-source-code.zip)

## Worked treatment

The 2025 facility file lists **012500**, Alabama, with a capped wage index of **0.8400**. Consider an illustrative covered July 1 treatment for a 74-year-old patient weighing 70 kg at 170 cm, outside the onset period and with no eligible comorbidity. Assume the verified facility wage applies, ordinary volume, urban area, Medicare primary, deductible already met and no additional payment adjustments.

| Component | Amount |
| --- | ---: |
| Wage-adjusted base | $249.63 |
| Base after BSA factor 0.9720 (BSA 1.8097 m², BMI 24.2) | $242.6404 |
| Approved treatment including corrected Q3 post-TDAPA | $243.0957 |
| Beneficiary coinsurance, 20% | $48.61914 |
| Allocation to the ESRD network | $0.50 |
| Medicare payment to the facility, before sequestration | $193.97656 |

These shares preserve the arithmetic before cash rounding. The network amount comes from the Medicare program share. The patient or secondary payer owes whatever the applicable responsibility rules establish on the actual claim. This example assumes a non-dual beneficiary without another payer and does not establish that the facility served this patient. [SSA §1881(b)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partE-sec1395rr.pdf) · [Claims Processing Manual, ch. 8 §§10.4 and 110](https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/downloads/clm104c08.pdf#page=56)

```sh
python3 scripts/dialysis_fee.py --cache ../payment-evidence \
  --service 2025-07-01 --as-of 2026-12-09 --ccn 012500 \
  --height-cm 170 --weight-kg 70 --age 74 --eligibility standard \
  --onset maintenance --comorbidity none --volume ordinary --area urban
```

Use `standard` only for one documented, covered full adult in-center outpatient ESRD hemodialysis treatment at a certified facility, within authorized frequency and billing requirements. It affirms the applicable facility and wage assignment, deductible satisfied, Medicare primary, and no extra amount for training, outliers, TDAPA drugs including eligible phosphate binders, TPNIES, ETC, QIP, or other exceptions. Direct extras must be substantiated as absent. AKI, inpatient, home/per-diem, pediatric and otherwise exceptional cases require their own payment methods. Sequestration and claim-level rounding remain downstream. [2025 per-treatment regulation](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol2/pdf/CFR-2025-title42-vol2-sec413-230.pdf)

## What changed in the published post-TDAPA amount

| Dated evidence | What it establishes |
| --- | --- |
| November 12, 2024 final rule, 89 FR 89135 | The published initial Korsuva add-on for the 2025 treatment year was $0.4601 before case mix. |
| March 28, 2025, transmittal 13121 | The prior operational instruction also displayed $0.4601. |
| May 29, 2025, transmittal 13245 | CMS issued replacement instructions, effective for January 1, 2025 services. The corrected base amounts are $0.4684 for Q1–Q3 and $0.4873 for Q4, which also includes Jesduvroq. |
| July 2, 2025, 90 FR 29353 | CMS expressly reported correcting a calculation error, identified the original and revised figures, and confirmed publication via transmittal 13245. This establishes a public availability bound for the corrected figure. |
| December 9, 2026 | The project first documents this reviewer's access to the checked files, including the later software archive containing the PY2025 routines. |

For the **same February treatment**, the Q1–Q3 base component increases by exactly **$0.0083**, or **0.83 cents**, before patient case mix or cash rounding. At a verified patient case-mix factor of 1.2500, the old amount is **$0.575125** and the corrected amount is **$0.585500**, a difference of **$0.010375**. The method stops before Q4 so the additional drug and a newly finalized component cannot be mistaken for this correction. CMS reported the rate calculation error. Its first internal programming date, whether a particular claim used the original figure, and whether anyone was paid incorrectly remain unestablished. [Originally published rule](https://www.govinfo.gov/content/pkg/FR-2024-11-12/pdf/2024-25486.pdf#page=52) · [Earlier operational instruction](https://www.cms.gov/files/document/r13121bp.pdf#page=6) · [Correction](https://www.cms.gov/files/document/r13245bp.pdf#page=7) · [CMS retrospective account](https://www.govinfo.gov/content/pkg/FR-2025-07-02/pdf/2025-12368.pdf#page=12)

```sh
python3 scripts/payment_review.py editions medicare-esrd-pps-2025 \
  --event service=2025-02-01 --audience public --as-of 2025-02-01
python3 scripts/payment_review.py editions medicare-esrd-pps-2025 \
  --event service=2025-02-01 --audience public --as-of 2025-07-02
python3 scripts/payment_review.py calculate medicare-esrd-post-tdapa-comparison \
  --event service=2025-02-01 --input patient_case_mix_10000=12500 \
  --audience public --as-of 2025-07-02
python3 scripts/payment_review.py corroboration medicare-esrd-pps-2025 \
  --audience public --as-of 2025-07-02
```

The comparison requires evidence for both publications. The `post_tdapa` edition history on the treatment method records their order, common service window, public availability and separate reviewer observations. Selecting a historical publication establishes what figure a source showed. Determining a claim payment requires the remaining treatment evidence. [Registry, hashes and source access](dialysis.json)
