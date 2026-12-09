# Original Medicare screening fecal occult blood claim

A 68-year-old beneficiary with Original Medicare Part B receives an immunoassay screening fecal occult blood test on November 1, 2024. An attending physician ordered it in writing. The last covered screening FOBT was in November 2023. The independent laboratory accepts assignment, bills one unit of G0328 without a modifier, and charges $18.00. These are illustrative claim facts.

| Claim line for November 1 | Amount |
| --- | ---: |
| Published national fee | $18.05 |
| Submitted charge, allowed amount and gross Medicare payment | $18.00 |
| Part B deductible and beneficiary coinsurance | $0.00 |
| Two-percent federal sequestration | $0.36 |
| **Medicare payment to the laboratory** | **$17.64** |

An $18.00 charge makes the final payment exact to the cent. At a $25.00 charge the fee caps the allowed amount at $18.05 and the exact post-sequester result is $17.689. The program reports the fractional amount in hundredths of a cent and leaves the cash-remittance field empty when a rounding convention would affect the answer. The federal reduction stays with the assigned supplier. For a denied line the program leaves beneficiary liability undetermined, including any separate issue of notice. [Statutory payment basis](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395l.pdf) · [Assignment and sequestration, § 906(d)(5)](https://www.govinfo.gov/content/pkg/USCODE-2024-title2/pdf/USCODE-2024-title2-chap20-subchapI-sec906.pdf)

## How the claim is decided

1. Verify Part B entitlement and Medicare primary status on the service date. The supported route is a clean, separately payable single-line professional claim submitted by the enrolled independent lab that performed the test, with appropriate CLIA certification and valid required claim identifiers. Take the laboratory and service to be in the continental U.S. with ordinary national CLFS payment. Facility packaging, referred tests, additional laboratory services, secondary payers, provider-level offsets and interest require another calculation.
2. Confirm that the test is for early detection in an asymptomatic beneficiary. The selected service is the nonwaived immunoassay, completed with the manufacturer-specified number of specimens, and billed as one unmodified G0328 line for one to three simultaneous determinations. The NCD establishes coverage of the immunoassay alternative to guaiac testing. The claims manual identifies the code and waives deductible and coinsurance. [NCD 210.3.B.1, historical transmittal](https://www.cms.gov/files/document/r12299ncd.pdf) · [Claims Processing Manual, chapter 18 §§ 60.1.1 and 60.2](https://www.cms.gov/files/document/r12299cp.pdf)
3. Check age 45 or older on the service date, a qualifying written order, and the latest covered screening FOBT of either type. Eleven full calendar months must have passed following the month of that test. November 2023 permits November 1, 2024. December 2023 is too recent. Age 45 reflects CMS's 2023 modification of the original age threshold. The 2024 regulation and CR 8881 identify the attending physician, physician assistant, nurse practitioner and clinical nurse specialist as qualifying orderers. [42 U.S.C. § 1395m(d)(1), (n)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partB-sec1395m.pdf) · [42 CFR § 410.37(a)–(c)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-sec410-37.pdf) · [CMS order instruction CR 8881](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/downloads/R176NCD.pdf)
4. Take the lesser of the actual charge and $18.05. The unmodified G0328 row in the CMS file records the rate in dollars and gives January 1, 2024 as the row's effective date. The file used in this review is the October 2024 quarterly release. [CMS quarterly file description](https://www.cms.gov/medicare/payment/fee-schedules/clinical-laboratory-fee-schedule-clfs/files/24clabq4) · [CLFS data ZIP](https://www.cms.gov/files/zip/24clabq4.zip)
5. Apply the two-percent federal reduction to the Medicare payment. Successive sequestration orders apply to Medicare service months on a separate statutory schedule. The FY 2024 order applied to Medicare services from April 1, 2024 through March 31, 2025, placing the November service within the FY 2024 order even though the federal fiscal year had changed. CRS subsequently documented those dates on printed page 13. [Signed order, 88 FR 16171](https://www.govinfo.gov/content/pkg/FR-2023-03-16/pdf/2023-05511.pdf) · [OMB FY 2024 calculation](https://bidenwhitehouse.archives.gov/wp-content/uploads/2023/03/BBEDCA_Sequestration_Report_and_Letter_3-13-2024.pdf) · [Statutory service-date rule](https://www.govinfo.gov/content/pkg/USCODE-2024-title2/pdf/USCODE-2024-title2-chap20-subchapI-sec906.pdf) · [CRS R48880, May 1, 2026](https://www.congress.gov/crs_external_products/R/PDF/R48880/R48880.4.pdf)

## Run the case

```sh
python3 scripts/payment_review.py calculate medicare-g0328-2024q4 \
  --event service=2024-11-01 --as-of 2026-12-09 \
  --input age=68 --input order=written-attending --input prior=2023-11 \
  --input assay=qualifying --input route=assigned-independent --input charge=1800
```

| Input | Accepted values and evidence |
| --- | --- |
| `age` | Age at service in whole years, or `unknown` |
| `order` | `written-attending` for a verified qualifying written order, `missing` for confirmed absence of one, or `unknown` |
| `prior` | Latest covered screening FOBT month in `YYYY-MM`, `none` after checking history, or `unknown` |
| `assay` | `qualifying` for the screening immunoassay and billing facts in step 2, `other` for another service, or `unknown` |
| `route` | `assigned-independent` for the verified setting in step 1, `other` for another route, or `unknown` |
| `charge` | Submitted charge in whole cents. Zero returns a separate no-charge result. |

Changing only `prior` to `2023-12` gives a frequency denial. Changing it to `unknown` requests history. A future month returns an inconsistent-history result. Changing `assay` to `other` routes the line outside the modeled service. The age, order and frequency denial branches determine disposition only for the identified screening service.

The service gate accepts October 1 through December 31, 2024. NCD version 7 took effect January 1, 2023, with separate implementation and replacement-transmittal dates. The [metadata](medicare-claim.json) records public access evidence, this reviewer's December 9, 2026 inspection, the retrospective report's publication timing, and the source hashes. A service date in 2024 is insufficient to assert that this reviewer then had any of the source files. [CMS NCD version history](https://www.cms.gov/medicare-coverage-database/view/ncd.aspx?ncdid=281&ncdver=7)
