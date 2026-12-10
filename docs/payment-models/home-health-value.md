# Medicare home health value-based purchasing in CY 2025

The expanded model’s first performance year was 2023 and its first payment year was 2025. The agency’s 2024 Annual Performance Report (APR) translates 2023 performance into a signed adjustment of up to 5% for Medicare fee-for-service final HH PPS claims with a Through date in 2025. The year of the report, performance year, payment year, contractor record effective date, source publication and reviewer access each have separate meanings. [CMS 2024 APR slides, especially 12–16](https://www.cms.gov/files/document/hhvbp-exp-cy24-ann-prf-rpt-slides.pdf)

The enabling authority is Social Security Act §1115A. The 2021 final rule expanded the model nationwide effective January 1, 2022. The compiled 2025 regulations describe the new-agency baseline, cohorts, score, percentage and adjustment to the final claim. This method consumes the published agency result. Reconstructing the original score from measure-level patient records, appeals or corrected reports requires additional evidence. [42 U.S.C. §1315a](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXI-partA-sec1315a.pdf) · [86 FR 62240](https://www.govinfo.gov/content/pkg/FR-2021-11-09/pdf/2021-23993.pdf) · [42 CFR §§484.345–484.375](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/xhtml/CFR-2025-title42-vol5-part484-subpartF.html)

## Agency evidence

The April 23, 2025 Provider Data Catalog archive contains a 2023 performance file with 11,969 unique agencies. The file lists 7,160 numeric adjusted payment percentages and explicitly classifies the remaining 4,809 agencies as ineligible for the report. The lookup pads five-digit numeric CCNs with one leading zero. An agency with a documented ineligibility footnote must also have a neutral HHA provider-specific factor in this review. Missing rows, missing dates, ambiguous MAC relationships and disagreements withhold a claim amount. [CMS April 23 archive](https://data.cms.gov/provider-data/sites/default/files/dataset-archives/theme/home-health-services/home-health-services_2025-04-23.zip)

The operational lookup selects the latest record effective by the claim Through date in each MAC relationship. Field 6 is the last day the outgoing MAC serviced the provider. Field 30, exported as `specialProviderUpdateFactor`, holds the HHA factor in five decimal places. The claims manual directs the MAC to enter 1.00000 when CMS provides no factor. To avoid importing a previous model year’s factor, this review requires an effective record within the 2025 payment year and agreement among active relationships. An inconsistent termination date is unresolved. The snapshot's export and row update dates do not establish an earlier reviewer's access to its bytes. [CMS Claims Processing Manual, chapter 3, Addendum A](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c03.pdf) · [CMS historical PSF data service](https://www.cms.gov/medicare/payment/prospective-payment-systems/historical-provider-specific-data-public-use-file-csv-format)

## Claim calculation

The source-backed entry point takes the billing CCN, assigned HIPPS, site FIPS, quality-reporting class and dated claim and agency records. Its `eligibility=verified` input requires a covered, Original Medicare primary, participating HHA claim, timely or excused notice of admission, verified classification and the other ordinary claim facts documented in the [home health payment model](home-health.md). This method resolves HHVBP and high-cost outliers. Separate items, late-notice deductions, secondary payer settlement, sequestration, later agency reconciliation and actual remittance remain outside this claim path.

The full PDGM or partial-period base and the payable outlier each receive the agency factor and round independently to the nearest cent, half up. The agency outlier cap runs before the factor. A LUPA uses the separately adjusted and rounded discipline totals and initial-visit premium. QV records the signed difference in cents between the adjusted total and the otherwise payable total. The CMS FAQ identifies MAC online claim history as a possible source for the QV amount. [CMS Claims Processing Manual, chapter 10](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c10.pdf) · [CMS HHVBP FAQ, Q5008–5009](https://www.cms.gov/priorities/innovation/media/document/hhvbp-exp-faqs)

Six synthetic claims were compared with the original CMS HHA Pricer 2.6.0 Java service using calculation version 2025.1. With paired published and PSF factors for CCNs 017000, 017009 and 017013, the negative and positive full payments were $2,504.41 and $2,568.81, the capped claim was $1,984.00 and the partial payment was $2,475.08. Two initial LUPAs produced $597.03 and $582.07. The agency factors are public. The claims and payment ledgers in these comparisons are synthetic.

## Retrospective source comparison

For the May 30, 2025 Through date, 9,666 published agency rows matched eligible provider-file evidence under the stated rules. Of these, 5,547 had a numeric percentage and 4,119 were documented ineligible with a neutral factor. There were 1,284 disagreements, including 1,269 of exactly 0.001 percentage point and 15 larger differences. A further 419 lacked an unambiguous current-year factor across active records, 310 lacked an active record, 287 had inconsistent termination evidence and 3 had an invalid operational factor. The two files also contained 10,154 historical provider identifiers with no public performance-year row. These categories enumerate source differences for that date, with both files available to this reviewer on December 9, 2026.

| Agency CCN | Public 2023 performance file for payment year 2025 | Provider field 30 | Dated corroboration |
|---|---|---|---|
| 017000 | −0.229%, line 2 | 0.99771, historical line 16 | Effective January 1, 2025, MAC 11001 |
| 027006 | +1.655%, line 121, implying 1.01655 | 1.01654, historical line 2270 | January 1 effective date and January 8 update. The October 2025 provider snapshot preserves the same factor. |
| 148350 | −4.718%, line 3239, implying 0.95282 | 1.00000, historical line 64328 | January 1 effective date and March 12 update, MAC 11001. October snapshot line 60871 preserves the same factor. |

The April, July, August and November 2025 archives preserve identical 2023 provider performance CSV bytes. Across all 1,284 disagreements, the October 1, 2025 provider file preserves the identical discrepancy for 1,271 agencies. Two agencies matched the public percentage in October. Seven lacked a qualifying current-year factor there and four had inconsistent termination records. For CCN 107345, the October file gives 0.99035. The later export contains a 1.00130 record effective May 4, 2025, last updated April 28, 2026. For CCN 147852, the October file gives 0.98138 and the later export gives 0.99919 effective March 17, 2025, last updated May 12, 2026. The retained export, row update, service-effective date and December 9, 2026 reviewer observation each answer a different historical question. Their cause, onset and effect on a paid claim remain open. An agency’s final APR, MAC claim history with QV, payment details, and subsequent corrections could distinguish publication precision, a contractor record revision, unresolved eligibility or an actual payment discrepancy. [CMS archive index](https://data.cms.gov/provider-data/api/1/archive/aggregate/theme/home-health-services/relative) · [October 2025 HHA provider file](https://www.cms.gov/medicare/medicare-fee-for-service-payment/prospmedicarefeesvcpmtgen/downloads/hha-psf.zip)

Run the following from the repository root with the pinned Lean toolchain and verified evidence cache. Omit `--ccn` from the first command for the nationwide screen. Add `--details` for the 1,284 agency identifiers, factors, contractor record dates and original row numbers.

```sh
python3.11 scripts/home_health_factors.py --cache "$PAYMENT_EVIDENCE_DIR" \
  --through 2025-05-30 --as-of 2026-12-09 --ccn 148350 --compare-october

python3.11 scripts/home_health.py --method medicare-home-health-value-2025 \
  --cache "$PAYMENT_EVIDENCE_DIR" --ccn 017000 --hipps 1FC11 --fips 01001 \
  --period-start 2025-05-01 --period-end 2025-05-30 --as-of 2026-12-09 \
  --eligibility verified --quality met --first-visit subsequent --period-class standard --span-days 30 \
  --visit-lines 2025-05-01/sn/16,2025-05-05/sn/16,2025-05-12/sn/16,2025-05-19/sn/16 \
  --claim-record 2025-06-01/synthetic-claim --agency-record 2025-06-01/synthetic-ledger \
  --prior-payments 1000000 --prior-outliers 47840
```
