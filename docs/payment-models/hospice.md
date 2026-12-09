# Original Medicare hospice payment for one day in FY 2025

A routine home care day in Autauga County, Alabama, pays **$440.85 gross** in the example below. Day 60 receives a $202.01 local base rate. The patient died six days later during that hospice election. Twelve documented quarter-hours of direct registered-nurse care and eight of direct social-worker care reach the daily limit of 16 combined units. The add-on is four hours at $59.71, or $238.84. No patient charge or provider cap settlement is calculated. [CMS FY 2025 payment instructions, tables 1–3](https://www.cms.gov/files/document/r12831cp.pdf) · [Hospice payment regulation](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol3/pdf/CFR-2024-title42-vol3-sec418-302.pdf)

## Reproduce the county calculation

From the repository root, with Python 3.11 or later and the pinned Lean toolchain, run the following commands. The fact-record identifier in the example refers to a synthetic packet available January 22, 2025. Use an anonymized reference to the records establishing the input facts for an actual review.

```sh
python3 scripts/payment_evidence.py ./payment-evidence --method medicare-hospice-day-fy2025
lake build
python3 scripts/hospice_county.py --cache ./payment-evidence \
  --service 2025-01-15 --as-of 2026-12-09 --county 01001 --location residence \
  --level routine --quality submitted --stay-day 60 --days-to-death 6 \
  --rn-units 12 --social-worker-units 8 --facts-record 2025-01-22/demo --ordinary-facts yes
```

The output identifies the CMS archive, member, source line, row digest, final area code 33860 and wage index 0.8475. For day 61 with identical facts, CMS changes the base components to the lower routine tier. For a death seven days after service, the visit lies outside the final seven days and the add-on is zero. For a death six days later, a packet dated only five days after service cannot establish the outcome. The calculation withholds the amount.

## National rates and the local wage index

| Level | Full FY 2025 rate | Reduced quality-reporting rate |
| --- | ---: | ---: |
| Routine home care, episode days 1–60 | $224.62 | $215.88 |
| Routine home care, day 61 onward | $176.92 | $170.05 |
| Continuous home care, 24 hours | $1,618.59 | $1,555.67 |
| Inpatient respite day | $518.78 | $498.61 |
| General inpatient day | $1,170.04 | $1,124.56 |

`--quality submitted` selects the full reporting rate and `reduced` the lower rate. The reviewer establishes the provider's effective quality determination. The local rate equals the published labor component times the final geographic index, plus the published nonlabor component. For continuous home care, the FY 2025 pricer truncates the adjusted hourly dollar amount to four decimals before applying the quarter-hour units. For the service intensity add-on, it rounds the adjusted hourly amount to cents first. The single-day amount rounds to the nearest cent, half up. [FY 2025 final rule, tables 9–12](https://www.govinfo.gov/content/pkg/FR-2024-08-06/pdf/2024-16910.pdf) · [CMS rate components](https://www.cms.gov/files/document/r12831cp.pdf) · [Official CMS Pricer source releases](https://www.cms.gov/pricersourcecodesoftware)

The corrected CMS file supports **3,222 distinct county or planning-region FIPS keys**, including 37 using a 50xxx transition code. The lookup uses the final capped geographic value. Northeastern Connecticut, FIPS 09150, uses transition code 50030 and index 1.0197. Hinesville, Georgia uses 0.8886. The lookup uses Connecticut's FY 2025 planning-region field. Identical key/rate outcomes on multiple lines retain all row references. Conflicting outcomes and statewide placeholder rows require review. [CMS corrected wage file](https://www.cms.gov/medicare/payment/fee-for-service-providers/hospice/hospice-regulations-and-notices/cms-1810-f) · [October 1 correction](https://www.govinfo.gov/content/pkg/FR-2024-10-01/pdf/2024-22495.pdf)

Routine and continuous care use the beneficiary's residence for the claim period. Respite and general inpatient care use the approved facility where that care was delivered. The wrapper requires the corresponding `--location` and a single verified county. A residence change, multiple inpatient facilities or uncertain county requires separate review of the billing-period location instructions. The generic `calculate` command accepts `wage_10000` as a conditional supplied input. The county wrapper performs the source-row lookup. [Claims Processing Manual, chapter 11, geographic value codes 61 and G8](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/2019downloads/R4393cp.pdf)

## Care and claim prerequisites

`--ordinary-facts yes` means a covered day of Original Medicare hospice care, valid election and certification, a freestanding hospice with an established quality tier, one ordinary billable level, verified inputs accessible to the selected audience, and one applicable claim location. Specify `other` or `unknown` for unresolved facts. The model computes a provider amount before sequestration, provider-wide aggregate and inpatient caps, and beneficiary collections. Attending-physician fees, beneficiary drug or respite coinsurance, contractual payments, hospital-based billing exceptions and multiday line rounding require separate review. [42 USC 1395f(i)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partA-sec1395f.pdf)

- **Routine home care** requires the one-based covered hospice episode day, counted across levels and hospice providers. Prior covered days follow the patient when readmission occurs within 60 days of discharge. A gap exceeding 60 days resets the count. Supply documented direct RN and social-worker time as separate whole 15-minute units. Exclude LPN time and telephone social work from the add-on. A numeric `--days-to-death` means the election ended by death that many calendar days after service. Zero is the day of death. Use `no-death` after confirming that the death-discharge condition does not apply. Use `unknown` if the outcome is unavailable. Verified zero direct units allow a zero add-on even with unknown mortality. [CMS implementation of hospice payment reforms](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R3326CP.pdf)
- **Continuous home care** requires a brief crisis and qualifying, predominantly nursing care at home. Supply `--quarter-units` and its nursing subset `--nursing-units` for a midnight-to-midnight day. The ordinary calculation accepts 32–96 nonoverlapping units and a nursing majority. Fewer than 32 requires routine home care review. An exact half requires review because the benefit manual says more than half and the claims instruction uses at least half. The model also refers overlapping care and uncertain classifications for review. [CMS benefit manual §40.2.1](https://www.cms.gov/regulations-and-guidance/guidance/transmittals/downloads/r188bp.pdf) · [CMS claims instruction](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R3326CP.pdf)
- **Inpatient respite** requires short-term caregiver relief at an approved facility and `--respite-day` 1–5. Day six or later redirects to routine home care rate and geography review. **General inpatient** requires documented symptom or pain management that cannot be managed in another setting. For both inpatient categories, the ordinary day must qualify for inpatient billing. A live discharge day requires the appropriate home rate and separate assessment. An inpatient death day can qualify for the inpatient rate. [42 CFR 418.302(b) and (e)](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol3/pdf/CFR-2024-title42-vol3-sec418-302.pdf)

## Retrospective evidence

The FY 2025 service window runs from October 1, 2024, through September 30, 2025. CMS issued the rate transmittal on September 11, posted the corrected wage file September 13 and implemented the rate update October 7. The manual change effective May 22, 2025, directs users to the Java Pricer. The registered Java distribution contains the historical FY 2025 calculation. This review verified those bytes on December 9, 2026. Source access and the availability of the claim evidence each have their own cutoff checks. [May 2025 manual change](https://www.cms.gov/files/document/r13089cp.pdf) · [Authority records](hospice.json)

HHS OIG estimated that inappropriate general inpatient billing in 2012 cost Medicare $268.1 million. Its sampled medical records often supported routine home care. This finding corroborates the historical relevance of the level-of-care check. Attribution to an individual FY 2025 claim requires its own medical and billing evidence. The `corroboration` command can retrieve the report separately using its public or reviewer access date. [OIG report, printed pp. 8–10](https://oig.hhs.gov/documents/evaluation/2640/OEI-02-10-00491-Complete%20Report.pdf)

```sh
python3 scripts/payment_review.py corroboration medicare-hospice-day-fy2025 \
  --audience public --as-of 2016-03-30
PAYMENT_EVIDENCE_DIR=./payment-evidence python3 -m unittest discover -s checks -p test_hospice.py -v
```
