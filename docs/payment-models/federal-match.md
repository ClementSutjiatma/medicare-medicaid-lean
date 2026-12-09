# Medicaid federal matching and family-planning cost sharing

For a $100 net payment for ordinary medical assistance in Arizona in federal fiscal year 2025, the federal share is **$65.65** and the nonfederal share is **$34.35**. For a $60 qualifying fee-for-service family-planning payment in Iowa, the federal share is **$54**, the nonfederal share is **$6**, and the beneficiary cost sharing is **$0**. These examples assume an eligible, already-priced expenditure. Provider fee schedules and records of actual payment supply that input.

## Ordinary Title XIX medical assistance

The executable contains all **56 rows** of the HHS FY 2025 regular FMAP table, including DC, American Samoa, Guam, the Northern Mariana Islands, Puerto Rico and the U.S. Virgin Islands. Enter a two-letter jurisdiction code. `VI` and `MP` identify the Virgin Islands and Northern Mariana Islands. The applicable fiscal year runs from October 1, 2024 through September 30, 2025. For state-agency payments to service providers, the payment date fixes the expenditure quarter. A service delivered in September and paid in October can fall in different service and expenditure fiscal years. [FY 2025 rate table](https://www.govinfo.gov/content/pkg/FR-2023-11-21/pdf/2023-25636.pdf) · [Expenditure-quarter rule, 45 CFR § 95.13(b)](https://www.govinfo.gov/content/pkg/CFR-2024-title45-vol1/pdf/CFR-2024-title45-vol1-sec95-13.pdf)

| Jurisdiction and expenditure date | Rate applied to an eligible ordinary expenditure | Source of variation |
| --- | ---: | --- |
| Arizona, March 1, 2025 | 65.65% | The original table gave 64.89%. HHS published the retroactive disaster adjustment on November 29, 2024. |
| North Carolina, September 30, 2025 | 70.06% | The 65.06% table rate plus the qualifying five-percentage-point increase. |
| South Dakota, June 30, 2025 | 58.07% | The five-point increase still applies. |
| South Dakota, July 1, 2025 | 53.07% | The temporary increase expired after June. |
| District of Columbia, March 1, 2025 | 70.00% | Title XIX state-plan medical assistance. |
| Puerto Rico, March 1, 2025 | 76.00% | Dollar availability is separately limited by the applicable territorial allotment. |
| American Samoa, Guam, Northern Mariana Islands and U.S. Virgin Islands, March 1, 2025 | 83.00% | The same separate allotment check is required. |

The 2024 disaster-recovery notice expressly applies to Arizona's FY 2025 expenditures. Section 1905(ii) supplies the expansion incentive. CMS identified North Carolina and South Dakota as qualifying states and recorded their distinct end quarters in its September 2024 communications. The model uses those state and date facts from the communications. Their Part D contribution-dollar tables serve a different program. [Arizona adjustment, Table 2](https://www.govinfo.gov/content/pkg/FR-2024-11-29/pdf/2024-27938.pdf) · [42 U.S.C. § 1396d(b), (aa), (ff), (ii)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXIX-sec1396d.pdf) · [CMS initial-quarter confirmation](https://www.medicaid.gov/state-resource-center/downloads/covid-state-medicaid-director-letter-oct-dec-2024-phased-down-state-contributions.pdf) · [CMS end-quarter confirmation](https://www.medicaid.gov/state-resource-center/downloads/covid-state-medicaid-director-letter-jan-sep-2025-phased-down-state-contributions.pdf)

```sh
python3 scripts/payment_review.py calculate medicaid-fmap-fy2025 \
  --event expenditure=2025-03-01 --as-of 2026-12-09 \
  --input jurisdiction=AZ --input category=ordinary \
  --input expenditure_cents=10000 --input territory_remaining=na
```

| Input | Meaning |
| --- | --- |
| `category=ordinary` | A documented, allowable state-plan FFS medical-assistance payment subject to regular Title XIX FMAP and, where applicable, the NC/SD incentive. Assumes authorized nonfederal financing and no sanction, special rate, recoupment or previously reimbursed expenditure. |
| `category=special` | Select for ACA newly eligible adults, enhanced-match children, IHS, family planning, qualifying enhanced preventive or other specially matched services, DSH, administration, demonstrations and nonstandard financing. The ordinary calculation stops. |
| `category=ineligible` or `unknown` | Confirmed nonmatchable expenditures and unresolved class or documentation have different outcomes. |
| `expenditure_cents` | Verified nonnegative, net eligible state-agency payment to the provider in cents. The input is net of applicable recoveries and other credits. The rule quotes the verified input without assuming that billed charges establish allowable costs. |
| `territory_remaining` | Use `na` for the 50 states and DC. For a territory, enter independently verified cents available under the applicable cap, accounting for adjustments, reservations and prior draws, or enter `unknown`. |

For a Puerto Rico expenditure of $100 with $50 of applicable federal allotment remaining, the statutory split is $76 federal and $24 nonfederal. Of the federal portion, $50 fits within the supplied cap and $26 exceeds it. The result leaves financing of the $26 undetermined. An unknown balance leaves the amount available under the cap unresolved. Distinct allotments or spending outside the territorial cap require separate treatment. [42 U.S.C. § 1308(f), (g)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXI-partA-sec1308.pdf)

## Family-planning fee-for-service payment

A state may not impose cost sharing on qualifying family-planning services and supplies, including qualifying contraceptives. The federal share of the eligible state FFS expenditure is 90%. The ordinary state FMAP and the NC/SD increase do not apply to that calculation. [42 U.S.C. § 1396b(a)(5)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXIX-sec1396b.pdf) · [42 CFR § 433.10(c)(1)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec433-10.pdf) · [42 CFR § 447.56(a)(2)(ii)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec447-56.pdf)

```sh
python3 scripts/payment_review.py calculate medicaid-ffs-family-planning-fy2025 \
  --event service=2025-03-01 --event expenditure=2025-03-01 --as-of 2026-12-09 \
  --input jurisdiction=IA --input service_class=covered-family-planning --input expenditure_cents=6000
```

`covered-family-planning` affirms an enrolled, eligible person voluntarily received a qualifying family-planning service or supply under the approved plan from an authorized private provider and the actual net paid amount qualifies for the 90% rate. The program accepts the 50 states and DC. A service related to a family-planning visit can require another classification. Use `other` or `unknown` when the claimed service does not qualify or its classification requires review. Waiver-only benefits, IHS facilities, territories, managed-care payments and services billed under another benefit require their own payment rules. [Family-planning benefit definition](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXIX-sec1396d.pdf) · [Cost-sharing statute](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXIX-sec1396o.pdf)

Both examples use exact ten-thousandths of a cent for federal and nonfederal shares. Divide those integers by 1,000,000 to obtain dollars. Beneficiary cost sharing is reported in cents. The state-funded portion may include a lawful local contribution. Share calculations preserve fractional cents and leave reconciliation and final draw rounding to the relevant financial records. The [source registry](federal-match.json) records effective intervals, reviewed intervals and dated access evidence separately. All source editions used in these examples have reviewer access evidence dated December 9, 2026.
