# Medicaid coverage for relocating military families

Public Law 119-75 §6103 establishes three duties for an origin state beginning January 1, 2030. The individual must meet the military relocation, home and community-based services (HCBS), and Medicaid enrollment conditions. A dependent must meet the Secretary’s definition and relocate with the qualifying member. The former-member route requires a service-related move and a last active-duty day no more than twelve months ago. This implementation covers moves and decisions in calendar 2030 between the states and D.C. [Enacted law, 140 Stat. 639–640](https://www.govinfo.gov/content/pkg/PLAW-119publ75/pdf/PLAW-119publ75.pdf#page=467) · [CMS All State Call, slide 14](https://www.medicaid.gov/resources-for-states/downloads/covid19allstatecall02242026.pdf#page=14)

| Decision | Evidence and result |
| --- | --- |
| Origin-state residency | Treat a qualifying individual as an origin-state resident for Medicaid eligibility unless the individual voluntarily opts out. Ordinary eligibility following an opt-out remains a separate decision. |
| Place on a waiting list | Check whether, at relocation, the individual was on a state-maintained, capacity-limited §1115(a) or §1915(c) HCBS list meeting §1902(yy)(2). Retain the person until voluntary removal or until a slot becomes available and the state assesses and decides eligibility. A denial also requires exhaustion of the fair-hearing opportunity. |
| Payment in the relocation state | The origin-state plan or waiver must cover the furnished assistance, and it must be available in the relocation state consistent with applicable federal guidance. The implementation returns the statutory condition. The service rate, actual remittance and other payers require their own records. |

An individual receiving defined HCBS must be enrolled. Someone on the described waiting list may qualify if the individual would enroll under §1902(a)(10)(A)(ii)(VI) upon receiving HCBS. The replay includes a dependent whose hearing is still available. The state retains the person on its waiting list even though the assessment denied eligibility for the slot. A separate example shows that declining the special residency treatment and electing removal from the list are different decisions. [ARPA §9817](https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf) · [Scope and input fields](military-relocation.json)

A 2026 reviewer may model the enacted 2030 rule with expressly hypothetical future facts. A claim labeled as an observed determination needs evidence dated through the decision and available by the cutoff. Actual 2030 enrollment, guidance, service availability and expenditure remain unknown as of December 9, 2026.

```sh
python3 scripts/payment_review.py replay medicaid-military-hcbs-relocation-2030 --as-of 2026-12-09
```
