# Part D expedited notices and written confirmation

A plan can make an expedited decision and notify everyone on time, yet mail the enrollee’s confirmation late or omit a required explanation. The two notice methods report the initial decision time, notice to all required recipients, the enrollee’s first communication, mailing and contents separately. They cover approved expedited initial drug-benefit requests made directly by an enrollee. Representative routing, reimbursements, redeterminations and individual payment require other authority and facts.

| 42 CFR §423.572 | October–December 2009 | July 6–December 9, 2026 |
|---|---|---|
| Oral notice, paragraph (b) | A wholly or partly adverse oral determination requires written confirmation mailed to the enrollee within three calendar days. | The same deadline applies to an adverse or favorable oral determination. |
| Favorable content, (c)(1) | Specific reasons for the determination in understandable language. | Explain the approval conditions in readable and understandable form. |
| Wholly or partly adverse content, (c)(1)–(2) | Specific reasons in understandable language, the right to redetermination, standard and expedited processes, the right and conditions to obtain expedited review, the remainder of the appeal process and other CMS-specified requirements. | Approved language in readable, understandable form, specific reasons for denial, the redetermination right, both review processes, the expedited request right and conditions, and the other aspects of the appeal process. |

Instruction 87 in the April 15, 2010 final rule revises paragraphs (b) and (c). Its DATES field gives June 7, 2010 as the effective date and generally defers applicability until contract year 2011, subject to the stated exceptions. The executable comparisons use the text of the two verified annual sections within their separate project review windows. [2009 annual section](https://www.govinfo.gov/content/pkg/CFR-2009-title42-vol3/xml/CFR-2009-title42-vol3-sec423-572.xml) · [Final rule DATES](https://www.govinfo.gov/content/pkg/FR-2010-04-15/pdf/2010-7966.pdf#page=1) · [Instruction 87, 75 FR 19823](https://www.govinfo.gov/content/pkg/FR-2010-04-15/pdf/2010-7966.pdf#page=146) · [Modern annual section](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/xml/CFR-2025-title42-vol3-sec423-572.xml)

The calendar runs from the first oral notice to the enrollee. A call to the prescriber alone cannot establish it. For a Friday oral notice, the last timely mailing day is Monday, including weekends. A Monday evening mailing can be timely more than 72 elapsed hours after Friday morning. The mailing event requires evidence of dispatch to the enrollee, separate from a print date, an attempted call or a delivery date. Record `none-through-review` only when the reviewed history establishes absence. Use `unknown` for missing evidence.

Each `initial_content` and `confirmation_content` input is a JSON object keyed by the criteria in the method fixtures. Each key takes `present`, `absent` or `unknown`. Omitted keys stay unverified. The review lists all three groups separately for each actual communication. With an unknown outcome, only elements common to all outcomes are assessed. A reviewer must establish the relevant CMS requirements for the historical residual criterion. In the modern edition the guidance addresses the applicable standardized denial form and additional notification duties. The model checks the listed regulatory elements and leaves a full form audit open. [CMS guidance, §§40.12.2–3](https://www.cms.gov/Medicare/Appeals-and-Grievances/MMCAG/Downloads/Parts-C-and-D-Enrollee-Grievances-Organization-Coverage-Determinations-and-Appeals-Guidance.pdf#page=51)

## Replaying a case

```sh
python3.11 scripts/payment_review.py calculate medicare-partd-expedited-notice-2009 \
  --event request=2009-10-02 --as-of 2026-12-09

python3.11 scripts/payment_review.py calculate medicare-partd-expedited-notice-2026 \
  --event request=2026-07-10 --as-of 2026-12-09
```

Record elapsed minutes since receipt and the local minute of the request day. With a documented constant offset use `fixed-local-offset`. When local clocks change, the `clock` field accepts documented dates, for example `{"basis":"documented-local-dates","through":"2026-11-03","first":"2026-10-30","mailed":"2026-11-02"}`. Omitting an observed communication’s local date leaves that part of the mailing calculation unresolved. An ordinary initial deadline still uses elapsed hours. For a modern exception, civil dates alone do not establish the elapsed instant ending day 14. That calculation remains open in the documented-dates mode even when the mailing deadline is established. For the complete initial determination and independent-review referral provisions, use the companion timing methods. [Initial determination and referral](part-d-expedited.md)

A verified record must be accessible by the selected reviewer cutoff and cover the decision history through the last observation. An explicitly dated illustrative stipulation is reported as such. The policy sources have independent access bounds and legal review windows. If the record cannot establish an earlier medical-exigency deadline, timing against the statutory outer limit is labeled accordingly.
