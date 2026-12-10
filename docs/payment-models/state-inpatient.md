# South Carolina Medicaid inpatient psychiatric hospital payment

South Carolina pays a contracted freestanding short-term psychiatric hospital **$800 for each covered day** under its state plan. A child admitted October 21, 2024, and discharged October 24 has three covered days. In the ordinary FFS case below, the hospital is owed **$2,400**, Medicaid owes **$2,400**, and the family owes **$0** for the facility claim. This is a synthetic stay at a published rate. [CMS-approved SC SPA 24-0015, Attachment 4.19-A, pp. 1, 3 and 17](https://www.medicaid.gov/medicaid/spa/downloads/SC-24-0015.pdf)

## Which stay qualifies

The implementation accepts both admission and discharge during October–December 2024. South Carolina’s June 24 bulletin makes the **admission date** determine the payment method for the whole stay. An admission before July 1 remained under the earlier DRG method even if the patient was still hospitalized on July 1. CMS approved the change December 19, 2024, with July 1, 2024 as the effective date. The reconstructed October stay therefore predates approval. The archive records reviewer access to the actual source files on December 9, 2026. [State implementation bulletin, p. 2](https://www.scdhhs.gov/sites/dhhs/files/2024-6-24-Inpt-Psych-PRTF.pdf) · [CMS approval letter](https://www.medicaid.gov/medicaid/spa/downloads/SC-24-0015.pdf#page=2)

| Evidence | Requirement for this calculation |
| --- | --- |
| Enrollment | A South Carolina beneficiary ages 1–17 throughout the stay with verified full FFS coverage under 42 CFR 435.118. The federal exemption makes beneficiary cost sharing zero. Managed care, other eligibility categories and unknown status require separate review. |
| Hospital and setting | An in-state, enrolled, contracted **freestanding short-term psychiatric hospital** providing acute inpatient care. General hospital psychiatric units, long-term hospitals, residential treatment facilities and outpatient services have different payment rules. |
| Admission and ongoing coverage | A documented, nonemergency admission with the required advance independent certification of need, including physician authorization, and QIO authorization. The supplied authorization interval covers the actual dates of continuous medically necessary acute care. |
| Billing and adjustments | Billed days agree with the covered calendar days. All facility claim and treatment documentation is complete. The record confirms Medicaid is the sole payer and facility-specific adjustments under Attachment 4.19-A, p. 3 item 9, applicable to this claim equal zero. |

The service-specific manual identifies eligible populations, the QIO’s authorization function and the certification of need. The under-21 group in that manual is broader than the ages and eligibility category checked here. The hospital manual counts full calendar days at midnight and excludes the discharge day. The authorization’s through-date includes the last **covered service day**. An authorization through October 23 is sufficient for an October 24 discharge. The method also reconciles billed days and rejects a fourth day entered for the example stay. [SC Psychiatric Hospital Services Provider Manual, part II](https://provider.scdhhs.gov/internet/pdf/manuals/Psychiatric/Manual.pdf) · [SC Hospital Services Provider Manual, Covered Days](https://www.scdhhs.gov/sites/dhhs/files/documents/Hospital%20Services%20Provider%20Manual.pdf#page=12) · [42 CFR 447.56(a)(1)(i)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec447-56.pdf)

The attachment identifies education, capital and ancillary adjustments where applicable, as well as separate cost settlements and DSH payments. The full facility-claim amount below requires documented zero applicable claim adjustments. Professional claims, supplemental payments and hospital-wide settlements need their own records. Section I.C.10 excludes this class from the special DRG outlier, transfer and readmission policies from July 1. Same-day dispositions, interrupted stays, leave, noncovered days, emergencies and another payer require review. The payable branch assumes no such circumstances. [SC SPA 24-0015, Attachment 4.19-A, p. 3](https://www.medicaid.gov/medicaid/spa/downloads/SC-24-0015.pdf#page=6)

## Replay

```console
python3 scripts/payment_review.py replay sc-medicaid-short-term-psychiatric --as-of 2026-12-09
lake env lean --run PaymentMain.lean sc-medicaid-short-term-psychiatric 2024 10 21 2024 10 24 child-ffs-435118 15 contracted-short-term yes 20241021 20241023 3 yes
```

After the event dates, the fields are coverage, age, hospital type, certification of need, QIO authorization start and inclusive end, billed days, and ordinary-claim evidence. A missing date or certification, an authorization through October 22, four billed days, or unresolved facility adjustments returns a review reason without an estimated payment. Lean also checks a three-day stay spanning October 31 to November 3.
