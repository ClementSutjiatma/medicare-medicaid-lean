# Medicare laboratory specimen collection and travel in 2024 and 2025

A visiting independent laboratory can receive a fee for collecting a specimen and, separately, its share of the technician's travel. Both methods use the date of service to select the annual rate. The cutoff controls which source editions the reviewer or public could have accessed. These amounts are gross allowances before remittance adjustments. Medicare waives the annual deductible and coinsurance on the covered collection and travel. [SSA §1833(h)(3)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395l.pdf) · [CMS 2024 instructions](https://www.cms.gov/files/document/r12443cp.pdf) · [CMS 2025 instructions](https://www.cms.gov/files/document/r13078cp.pdf)

| Date of service | General collection | SNF or laboratory acting for HHA | P9604 flat trip, before division | P9603 per eligible mile |
| --- | ---: | ---: | ---: | ---: |
| 2024-01-01 through 2024-12-31 | $8.83 | $10.83 | $11.30 | $1.13 |
| 2025-01-01 through 2025-12-31 | $9.09 | $11.09 | $12.00 | $1.20 |

## One collection fee per patient encounter

The `medicare-clfs-specimen-collection` method requires an actual paid CLFS diagnostic test, medical necessity, and collection by the trained technician who personally draws the blood by venipuncture or obtains urine by catheterization. Covered settings are the beneficiary's home when homebound, or a nonhospital inpatient facility where the patient is confined and qualified staff are unavailable to collect the specimen. The lab must be eligible for separate Part B reimbursement in this setting. Entry of `clfs_test_paid=yes` affirms that the corresponding test qualifies for this payment route, including any applicable consolidated-billing review. [42 CFR 414.523(a)(1)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol3/pdf/CFR-2024-title42-vol3-sec414-523.pdf) · [CMS claims-processing manual, chapter 16 §60.1](https://www.cms.gov/files/document/r13078cp.pdf#page=12)

For `homebound` and `facility-no-staff`, the laboratory acts on its own behalf, and the latter setting is a nonhospital inpatient facility other than an SNF. The method selects 36415 for venipuncture, P9612 for single-patient catheterization and P9615 for the multiple-patient catheterization classification. The latter is the fee for this patient's encounter, not a multiplier. For `snf-no-staff` or `homebound-hha`, the method selects G0471 for either qualifying collection and adds the statutory $2 supplement. A pickup, unqualified collector, facility with available qualified staff, unsupported specimen or duplicate draw receives no separate allowance under this rule. A series of specimens taken for one test counts as one encounter. Missing facts produce a review outcome. A zero separate allowance does not establish patient liability. [SSA §1834A(b)(5)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395m-1.pdf) · [CMS collection codes and conditions, pp. 3–4](https://www.cms.gov/files/document/r13078cp.pdf#page=3)

## One apportioned travel allowance per beneficiary

The `medicare-clfs-specimen-travel` method takes evidence that this beneficiary's collection fee was paid on this trip. A duplicate travel allowance and a trip without a paid collection for the beneficiary receive no separate allowance. Count only eligible stops and Medicare beneficiaries for whom a fee was paid. Eligible miles run from the trip's starting point through eligible collection locations to its ending point. Exclude unrelated detours, non-Medicare collections, pickup-only stops, personal travel and visits without a collection. This method accepts documented whole eligible miles. A trip with fractional mileage or uncertain allocation requires separate review. [42 CFR 414.523(a)(2)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec414-523.pdf) · [CMS travel eligibility and proration](https://www.cms.gov/files/document/r13078cp.pdf#page=4)

- For **one eligible location and at most 20 eligible round-trip miles**, P9604 pays ten times the annual per-mile rate, divided equally among the eligible beneficiaries.
- For **more than 20 eligible miles or more than one eligible location**, P9603 pays the annual mileage rate times eligible miles, divided equally among the eligible beneficiaries.

CMS's 2025 flat-trip example sends a technician 7 miles each way to one nursing home. The technician collects from three Medicare beneficiaries, in addition to a non-Medicare patient and a pickup-only service for a fourth Medicare beneficiary at the same facility. The $12 trip yields **$4.00 for each of the three payable Medicare collections**. A separate example has 80 eligible miles across two collection sites for three Medicare beneficiaries after excluding 10 miles for a non-Medicare stop. P9603 pays **$96.00 for the trip and $32.00 per beneficiary**. Results preserve fractional cents, so rounding individual claim remittances remains a separate step. [CMS worked examples](https://www.cms.gov/files/document/r13078cp.pdf#page=7)

## Replay

```sh
python3 scripts/payment_review.py calculate medicare-clfs-specimen-collection \
  --event service=2025-07-01 --as-of 2026-12-09 \
  --input setting=snf-no-staff --input specimen=venous-blood \
  --input clfs_test_paid=yes --input trained_personal_draw=yes \
  --input medically_necessary=yes --input encounter=first

python3 scripts/payment_review.py calculate medicare-clfs-specimen-travel \
  --event service=2025-07-01 --as-of 2026-12-09 \
  --input collection_fee_paid=yes --input trip=first --input eligible_miles=14 \
  --input paid_locations=1 --input paid_beneficiaries=3
```

The 2024 manual revision took effect for January 1 services and carried a February 7 implementation date. The operative 2025 replacement transmittal was issued February 21, took effect for January 1 services, and identified March 25 as the implementation date. The retrospective review documents acquisition of the exact editions on December 9, 2026. The registry records these dates separately. [2024 transmittal](https://www.cms.gov/files/document/r12443cp.pdf#page=1) · [2025 replacement transmittal](https://www.cms.gov/files/document/r13078cp.pdf#page=1) · [Source registry](lab-collection.json)
