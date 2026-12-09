# TRICARE, VA and Indian health payments

Each method prices one outside-provider service or claim segment. The caller supplies its jurisdiction, service date, coverage determinations and applicable monetary inputs. The source registry holds the service window and access evidence for the edition. The examples use invented amounts.

| Method | Worked case | Evidence still needed for a real claim |
| --- | --- | --- |
| TRICARE with Medicare primary | A covered retiree incurs $120 before payer credits. Medicare covers $96 and another payer owes $5. TRICARE's sole-payer amount is $80. The coordinated benefit is $19. With a sole-payer limit of $15 it becomes $15. | Proof of dual coverage for this segment, adjudicated Medicare amount, amounts paid or payable by other payers, and independently calculated TRICARE sole-payer amount. |
| VA authorized community care | The contract for an authorized Alaska service omits a rate and the applicable Alaska schedule states $105. The schedule supplies $105. An unread contract leaves the result unresolved. | An eligible veteran, eligible provider, authorized referral, valid procurement contract or Veterans Care Agreement and the service-period rates. |
| Indian Health Service or participating tribal Purchased/Referred Care | On an authorized $100.01 outpatient charge, after review confirms that all prior rate methods are unavailable and there are no alternate payers, the 65% rule gives exactly $65.0065 before rounding. A Medicaid payment on the same item instead fixes the additional program payment at zero. | Ordering authority, eligibility, funds, priority, authorization, alternate-resource adjudication and any rate documentation. A tribal program must have agreed to subpart I in its contract or compact. |

**TRICARE.** Section 199.8(d)(1)(i)–(iii)(A) limits the coordinated benefit to both the remaining liability and what TRICARE would pay alone. Supply the gross liability once, before subtracting payer credits. The modeled branch is an ordinary purchased medical segment payable under both programs. Active-duty dependents, retroactive Medicare determinations, Part D, MA-PD and military-facility care require other rules. Sub-dollar disbursement and other claims-processing rules follow coordination. [32 CFR 199.8](https://www.govinfo.gov/content/pkg/CFR-2025-title32-vol2/pdf/CFR-2025-title32-vol2-sec199-8.pdf)

**VA.** Section 17.4035(a) generally limits the contractual rate to the applicable service-period Medicare rate. An applicable all-payer agreement supplies that ceiling under (b). A contract exceeding the ordinary ceiling produces a finding for review. Paragraphs (c) and (d) permit departures for highly rural areas and VA findings of impracticability. Supply the ordinary branch only after resolving both exceptions. Alaska follows (e), with the schedule fallback triggered by confirmed absence of a contractual rate. VA facility care, CHAMPVA and beneficiary copays require their own rules. [38 CFR 17.4035](https://www.govinfo.gov/content/pkg/CFR-2025-title38-vol1/pdf/CFR-2025-title38-vol1-sec17-4035.pdf)

**Indian health.** For an authorized non-subpart-D outpatient purchase, first use a negotiated amount qualifying under §136.203(a)(1). Otherwise select the lowest applicable rate from Medicare (including a waiver rate where applicable), a qualifying repricing arrangement and the amount established under the most-favored-customer provision. The 65% branch requires evidence that no Medicare rate exists and the alternatives are unavailable. A private rate that the reviewer has yet to obtain remains unknown. A paid Medicaid item permits a zero additional payment even when rates remain unknown. Other third-party cases are referred for coordination. The model reports the exact amount in hundredths of a cent and leaves any disbursement rounding open. [42 CFR 136.201](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol1/pdf/CFR-2025-title42-vol1-sec136-201.pdf) · [42 CFR 136.203](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol1/pdf/CFR-2025-title42-vol1-sec136-203.pdf)

Run the example expressions after building the library.

```sh
lake build
lake env lean --stdin <<'LEAN'
import Rules.FederalCare
open Rules.FederalCare
#eval tricareSecondary .medicarePrimaryJointlyCovered 12000 9600 500 8000
#eval vaCommunityRate .authorizedCommunityAlaska .absent .absent (.known 10500)
#eval indianPurchasedPayment .authorizedPurchasedOutpatient .checkedNoOtherPayer 10001 .absent .absent .absent .absent
#print axioms tricare_secondary_bounded
#print axioms alaska_contract_controls
#print axioms medicaid_payment_exhausts_prc
LEAN
```

Example service dates are July 1, 2025 for TRICARE and VA and October 1, 2025 for PRC. The project reviewer accessed these annual editions by December 9, 2026. The printed revision date identifies the legal text compiled on that date. It supplies no evidence that this reviewer had these PDFs on the service date.
