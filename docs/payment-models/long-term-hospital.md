# Medicare long-term care hospital discharge payments, FY 2025

For an ordinary, fully covered Original Medicare final stay at a participating LTCH, the method links the discharge bill to the immediately preceding hospital stay, selects the payment route and computes operating and capital comparators, short stays, and high-cost outliers. The claim's established MS-LTC-DRG must use v42.0 through March 31, 2025 or v42.1 from April 1. The national annual payment interval runs from October 1, 2024 through September 30, 2025. [CMS final rule](https://www.govinfo.gov/content/pkg/FR-2024-08-28/pdf/2024-17021.pdf) · [CMS grouper editions](https://www.cms.gov/medicare/payment/prospective-payment-systems/acute-inpatient-pps/ms-drg-classifications-and-software)

## Establish the claims and facility facts

Use separate dates for the prior hospital's discharge, the LTCH admission and discharge, the provider row, and the date the reviewer obtained all case evidence. The **direct** flag means direct admission from a qualifying subsection (d) hospital, documented across both stays. A prior discharge on the same or previous day passes the timing check. Record the covered ICU/CCU days supported by revenue centers 020x/021x on that earlier claim. A definitive absence of any such qualifying prior claim is represented by `prior-discharge none`, `direct no` and zero ICU days. An incomplete claim history is unresolved. [42 USC 1395ww(m)(6)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partE-sec1395ww.pdf) · [CMS CR 9015, BR 9015.13–.20](https://www.cms.gov/Regulations-and-Guidance/Guidance/Transmittals/Downloads/R1544OTN.pdf)

A nonpsychiatric/nonrehabilitation discharge qualifies for the standard rate when the transfer qualifies and either the preceding stay includes at least three qualifying ICU days or the final LTCH bill has the qualifying ventilation assignment, evidenced by PCS 5A1955Z. The regulation says “at least 96 hours,” while the ICD-10-PCS descriptor specifies greater than 96 consecutive hours. A duration alone cannot establish the billed code. Document the final assigned group and coding basis. The specified psych/rehab DRGs route to site-neutral payment even if both clinical criteria are met. [42 CFR 412.522](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part412-subpartO.pdf) · [CMS claims-processing instructions](https://www.cms.gov/files/document/r4529cp.pdf)

The provider workflow selects the latest applicable PSF record and joins it to the two FY2025 capped wage rows for its CCN. It uses the LTCH wage for the standard rate and the corrected IPPS-comparable wage for the comparator. The PSF supplies reporting status, geography, cost-of-living factor when applicable, teaching, bed size, SSI/Medicaid shares, cost-to-charge ratio and any DPP indicator. Use `--ccr-basis new-no-report` or `mac-unavailable` only with documentation of the qualifying alternative. An above-ceiling PSF CCR (over 1.368) also triggers Table 8C. An unlisted facility or nonnumeric fallback needs further review. [CMS final implementation instructions](https://www.cms.gov/files/document/r12869cp.pdf) · [CMS LTCH payment files](https://www.cms.gov/medicare/payment/prospective-payment-systems/long-term-care-hospital/regulations-notices/cms-1808-f)

## Payment branches

| Route | Computation |
| --- | --- |
| Standard, full stay | Wage-adjust the 72.8% labor share and apply COLA to the nonlabor share. Multiply by the MS-LTC-DRG weight. FY2025 full and reduced quality-reporting rates are $49,383.26 and $48,424.36. |
| Standard, short stay | Through the inclusive Table 11 threshold, blend 120% of the LTCH per diem times covered days with the capped IPPS comparator. The LTCH blend share is covered days divided by the smaller of the threshold and 25 days, capped at one. |
| Site-neutral | Compare estimated facility cost with the IPPS-comparable amount reduced by 4.6%. Use the lower amount, then apply the 0.949 high-cost-outlier budget-neutrality factor. The LTCH and IPPS per diem computations use their respective DRG means. |
| High-cost outlier | Pay 80% of excess estimated cost. Standard uses its base plus $77,048. The site-neutral IPPS branch uses the IPPS comparator before the 4.6% reduction plus $46,217, then applies 0.954 to the outlier. The site-neutral cost branch has zero outlier. |
| Facility DPP | When a documented facility-level DPP override applies, retain the ordinary route and show the adjustment to the IPPS-like full case amount including its applicable outlier. A settled determination and reinstatement can affect later reporting periods. |

[CMS final rule, Addendum V](https://www.govinfo.gov/content/pkg/FR-2024-08-28/pdf/2024-17021.pdf) · [42 CFR 412.522, .525, .529](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-part412-subpartO.pdf) · [CMS FY2025.1 Pricer implementation](https://www.cms.gov/files/zip/ltch-pricer-2027-0-v2-8-0-java-source-code.zip)

## Reproduce an adjudication

The example uses synthetic claim facts for a real dated provider row. Replace `CACHE` with the verified payment evidence directory. The record date is the date the complete final claim evidence was available to that reviewer.

```sh
python3 scripts/long_term_hospital.py --cache CACHE --ccn 012006 --drg 189 --grouper 42.0 \
  --admission 2024-12-28 --discharge 2025-01-15 --days 18 \
  --prior-discharge 2024-12-28 --direct yes --icu-days 3 --vent-code absent \
  --charges-cents 2000000 --facts-record 2025-01-15/synthetic-reviewed-bill \
  --ordinary-facts yes --as-of 2026-12-09
```

The standard full-stay payment is **$42,297.12**. For the 17-day fixture the short-stay payment is **$40,902.04**. The suite compares 20 cases against the FY2025.1 CMS executable, including high-cost, subthreshold, reduced-rate, Alaska, rural, teaching, spring-grouper and DPP scenarios. The DPP example changes the PSF flag hypothetically. It makes no finding about that facility. A separate January case at Hawaii CCN 122001 stops at the missing facility wage-table rows. [CMS Pricer executable](https://www.cms.gov/files/zip/ltch-pricer-2027-0-v2-8-0-executable-jar.zip)

## Retrospective check

CMS identified a hospital omitted from its rate-setting data and an MS-DRG assignment error in the historical claims. For the synthetic DRG 189 site-neutral IPPS case, Table 5’s original and corrected weights are 1.2375 and 1.2374. Holding all other factors constant gives **$7,117.97** and **$7,117.39**, a **$0.58** difference. This verifies the effect of one changed input. Actual payment or later adjustment would require the original claim, remittance, dates and contractor processing history. The correction was filed for public inspection September 27, published October 2 and applicable to FY2025 discharges starting October 1. The project obtained these precise data-file editions on December 9, 2026. [Published correction](https://www.govinfo.gov/content/pkg/FR-2024-10-02/pdf/2024-22501.pdf) · [Public inspection copy](https://public-inspection.federalregister.gov/2024-22501.pdf) · [CMS original and corrected Table 5](https://www.cms.gov/files/zip/fy-2025-ipps-final-rule-table-5.zip)

Further scope includes chart-to-DRG grouping, disputed prior-claim evidence and MAC overrides, interrupted or partially covered stays, lifetime reserve, exceptional provider or CCR approvals, cost-report DPP calculations and reinstatement, reconciliation, pass-through payments, beneficiary liability and final remittance. The source registry records rule, publication and reviewer dates independently.
