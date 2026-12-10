# California CalAIM pre-release expenditure authority

On October 2, 2024, an enrolled, pregnant adult at the participating Inyo County adult jail receives reentry case management from a qualified provider. At the time of service, the jail's documented expected release date is December 31. The service falls **exactly 90 calendar days before expected release**, within the period for this Title XIX expenditure authority. An otherwise identical case with an initial expected release of January 1 falls 91 days before release and is too early. These are illustrative records. [CMS reentry expenditure authority 13 and STCs 9.2–9.5](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-ca1.pdf)

The method checks whether the named service satisfies selected conditions for federal financial participation (FFP) in California's Medicaid expenditures. A positive result leaves the state expenditure amount, federal matching percentage, budget-neutrality calculation, provider payment and beneficiary responsibility undetermined. It also leaves separate authorities available for inpatient care, CHIP, youth facilities and other qualifying populations.

## Authority and implementation dates

| Date | What happened |
| --- | --- |
| December 29, 2021 | CMS approved the five-year extension of project 11-W-00193/9. The first demonstration year under the extension began January 1, 2022. The approved term ran through December 31, 2026. |
| January 26, 2023 | CMS approved the reentry amendment. Title XIX expenditure authority 13 permits qualifying pre-release services for up to 90 days immediately before expected release at a participating facility. |
| February 24, 2023 | California confirmed its acceptance in a signed letter. |
| March 6, 2024 | CMS approved the original reentry implementation plan. The approval and consolidated STCs retain the eligibility, service and readiness conditions. |
| October 1–2, 2024 | Inyo County began delivering services October 1. CMS signed the updated implementation plan on October 2. The plan specifies an October 1 effective date. |
| October 16, 2024 | CMS approved another CalAIM amendment. This implementation covers services through October 15. A release forecast can extend beyond the reviewed service interval. |

Section 1115 permits CMS to recognize specified project costs as state-plan expenditures. The 2021 extension established the project and its term. The subsequent amendment created the relevant exception to the inmate exclusion. [42 U.S.C. § 1315(a)(2)(A)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXI-partA-sec1315.pdf) · [2021 extension](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-ext-appvl-12292021.pdf) · [2023 reentry amendment](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-ca1.pdf) · [State acceptance](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-accept-ltr-02232023.pdf)

The STCs make federal claiming conditional on an approved implementation plan and facility readiness. The state reports first-phase implementation in Inyo in its 2024 monitoring report. The facility-level table identifies the Inyo adult jail's October 1 go-live. These records supply evidence of implementation. The registry records separate effective, approval and access fields, including December 9, 2026 as the date these particular editions were inspected. [March approval](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-reentry-plan-appvl-03062024.pdf) · [October update](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-reentry-intve-impltn-pln-aprvl-10022024.pdf) · [DHCS annual report, PDF pp. 4 and 24](https://www.medicaid.gov/media/file/calaim-1115-dy-20-annual-report-03282025.pdf) · [DHCS facility table](https://www.dhcs.ca.gov/calaim-transforming-medi-cal/justice-involved-reentry-initiative/go-live-partners-and-statusjustice-involved-reentry-initiative/) · [October 16 amendment](https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ca-calaim-dmnstrn-appvl-10162024.pdf)

## Run the case

```sh
python3 scripts/payment_review.py calculate ca-calaim-prerelease-90d \
  --event service=2024-10-02 --as-of 2026-12-09 \
  --input facility=inyo-adult-jail --input member=enrolled-pregnant-adult-inmate \
  --input service_class=reentry-case-management --input provider=qualified \
  --input expected_release=2024-12-31
```

| Input | Meaning |
| --- | --- |
| `facility` | `inyo-adult-jail` identifies the approved site. `not-participating` fails the site requirement. `other` and `unknown` leave the specific site's authority unresolved. |
| `member` | `enrolled-pregnant-adult-inmate` affirms Title XIX Medi-Cal enrollment, adult public-institution inmate status at service and current pregnancy. Use `not-medicaid-enrolled`, `other` or `unknown` for the corresponding alternatives. Other clinical categories warrant their own review. |
| `service_class` | `reentry-case-management` affirms actually furnished, documented case management within the service definition in Attachment W. `ordinary-custody` is outside this service authority. Use `other` or `unknown` when appropriate. |
| `provider` | `qualified` means a participating provider with the required experience, training, credentialing, scope of practice and applicable supervision for the service. Alternatives are `unqualified` and `unknown`. |
| `expected_release` | Use the civil date documented for the initial, stable release forecast at the time of service. Enter `changed` for revisions or a shifted service window, or `unknown` for missing or uncertain forecasts. Both request record review. |

The function subtracts calendar dates. Distances of 1 through 90 days qualify under the selected timing rule. A forecast matching the service date requests release-day review, and a forecast before the service date flags an expired forecast. The method assumes the record concerns a single period of custody, with the modeled benefit window still available under the approved plan. Actual release dates and records created after service require separate evidence in a retrospective review.
