# Home health notice of admission and the CY 2025 payment

`medicare-home-health-notice-2025` follows an Original Medicare primary home health PPS claim through its late-notice decision. It uses the accepted notice for the same agency, patient admission and uninterrupted course of care. The output covers the HH PPS component, including any payable outlier and the agency’s verified HHVBP adjustment, before sequestration. The HHA bears the filing reduction. The beneficiary owes zero for that reduction. [42 CFR 484.205(j)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/pdf/CFR-2025-title42-vol5-sec484-205.pdf) · [Medicare Claims Processing Manual, chapter 10, §§10.1.10.3, 40.2 and 40.4](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/clm104c10.pdf)

## From the admission to the claim

The final rule was published November 8, 2019. The NOA requirement applies to periods beginning January 1, 2022. The HHA must have obtained the initial-visit order and completed the initial visit before submission. One accepted NOA covers contiguous periods until discharge. Day zero is the admission date. The five calendar days after admission are timely. If the agency misses this deadline, all preceding affected days can reduce payment, including the initial five. The date of acceptance itself is payable. [84 FR 60645](https://www.govinfo.gov/content/pkg/FR-2019-11-08/pdf/2019-24026.pdf) · [CMS implementation requirements 12227.2.4–.2.4.2](https://www.cms.gov/files/document/r10977otn.pdf) · [Benefit Policy Manual, chapter 7, §10.4](https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/bp102c07.pdf)

| Condition on the reviewed claim | Model treatment |
| --- | --- |
| Notice timely, accepted before the current period, or a documented exception approved for this claim | Apply the ordinary covered amount and agency HHVBP adjustment. |
| Late initial notice on an ordinary full period | Compute the fraction of 30 for the covered late days. Round the reductions on the HHRG payment and the payable outlier separately to cents, then apply and round HHVBP on each remaining component. QF is the positive reduction and QV is signed. |
| Late notice on a low-utilization payment adjustment (LUPA) claim | The Pricer prices visits and any initial-visit supplement. FISS excludes only visits before the late accepted notice. The model uses the post-HHVBP discipline amount if every visit of that discipline is on the same side of receipt. For a mixed discipline it requires actual post-HHVBP amounts for each line, including any supplement, that reconcile to the Pricer discipline total. |
| Notice absent from a documented FISS history search for a 0329 claim | Use the admission-date substitute when the period begins at least 24 months after admission, or starts earlier and ends strictly after the anniversary. An ordinary missing notice, and a period that ends exactly at the anniversary after starting earlier, remain unresolved. |
| A shortened period incurs a late reduction, or two readings give different amounts | Withhold the gross and QF. Return the two conditional amounts when the full-period comparison has a verified basis. |

The source registry selects the annual group and wage files on their own service events. CR 13684 is selected by **claim receipt** and took effect for claims received January 1, 2025. Contractors implemented it January 6. Review cutoff is a separate clock for evidence of the notice, claim, decision, line allocation and agency records. A future decision cannot waive an earlier view of the claim. The model’s current CCN factor source can prevent replay as of 2025 even where the notice rule itself was public earlier. [CMS CR 13684](https://www.cms.gov/files/document/r12723otn.pdf) · [HHVBP factor resolution](home-health-value.md)

## Exception evidence

The claim record links the 0023-line KX and remarks to the evidence the agency supplied. Fire or disaster damage, a CMS/MAC system issue, delayed new-provider certification or credentials, and other events outside the agency’s control require contractor adjudication. A packet can also establish specified mandatory correction criteria. For a timely original submission returned for correction, the agency has two business days from its availability to resubmit. For an accepted notice requiring cancellation, it has two business days to cancel and two more after finalization to submit the replacement. Use an evidenced MAC calendar covering each relevant day. For documented system dark days, the original submission and eventual receipt must bracket the entire unavailable interval. The model independently checks for an avoidable correction, a partial submission, a wrong service-location identifier and an MBI change accessible more than two weeks before admission. A subsequent period needs its own exception request if affected. A qualifying dossier and a dated MAC decision are separate facts. [2024 chapter 10 instructions](https://www.cms.gov/files/document/r12577cp.pdf) · [CGS Medicare exception guidance](https://www.cgsmedicare.com/hhh/pubs/news/2022/12/cope3767.html)

## Reproduced continuing-period discrepancy

The published Medicare rule measures the deadline from admission. CMS instructs FISS to match a continuing claim to the admitted patient’s NOA through its billing CCN and admission date and send the recorded receipt to the Pricer. CGS describes a reduction for every affected period. The standalone CMS HHA Java Pricer 2.6.0, calculation version 2025.1, checks whether receipt occurs more than five days after the **current period From date** for the HHRG late penalty. A 1–5 day overlap with a later period can therefore yield two amounts. The admission-deadline calculation below assumes that these overlapping days are allocated to that later claim. [42 CFR 484.205(j)](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/pdf/CFR-2025-title42-vol5-sec484-205.pdf) · [FISS field mapping](https://www.cms.gov/files/document/r10977otn.pdf) · [CGS later-period guidance](https://www.cgsmedicare.com/hhh/pubs/news/2022/12/cope3767.html) · [CMS Pricer source and executable editions](home-health.md)

For synthetic May 1–30 care, county 01001, CCN 017000, met quality reporting, four nursing visits, reported 64 outlier units, and an agency factor of 0.99771, the following comparisons use cents rounded as above. Year-to-date payment/outlier balances before the claim supplied to the Pricer were $10,000.00/$478.40. The agency cap makes the outlier payable for the initial group and zero for the late/community group.

| Admission, HIPPS | Accepted NOA | Exception | CMS Pricer QF | CMS Pricer gross | Gross using the admission deadline |
| --- | --- | --- | ---: | ---: | ---: |
| May 1, 1FC11 | May 6 | None | $0.00 | $2,504.41 | $2,504.41 |
| May 1, 1FC11 | May 7 | Denied | $502.03 | $2,003.52 | $2,003.52 |
| May 1, 1FC11 | May 7 | Approved | $0.00 | $2,504.41 | $2,504.41 |
| May 1, 1FC11 | May 31 | Denied | $2,510.15 | $0.00 | $0.00 |
| April 1, 3FC11 | May 3 | Denied | $0.00 | $1,351.09 | $1,261.02 |
| April 1, 3FC11 | May 7 | Denied | $270.84 | $1,080.87 | $1,080.87 |

The six rows can be replayed against the published Java executable with the optional `HHA_PRICER_PORT` test in `checks/test_home_health_notice.py`.

The April 1/May 3 example exposes a **$90.07 candidate payment difference**. The amount uses a verified late/community HIPPS row. Confirming a paid error requires a matched real claim, the appropriate implementation version, the actual FISS-to-Pricer dates and flags, an exception record, QF/QV and remittance. Historical CMS reports document other filing failures. CR 12199 corrected erroneous denial of timely **2021 RAP LUPA** lines. CR 12461 released claims held by edit 39910 and specified zero-payment disposition where no separately payable 0274, 029x or 060x lines exist. CR 13684 documented an erroneous returned claim after a 24-month purge. Each has its own issue, effective and implementation dates. [CMS CR 12199](https://www.cms.gov/files/document/r10763otn.pdf) · [CMS CR 12461](https://www.cms.gov/files/document/r11155otn.pdf) · [CMS CR 13684](https://www.cms.gov/files/document/r12723otn.pdf)

## Run a review

From the repository root, set `PAYMENT_EVIDENCE_DIR` to the existing verified archive. This synthetic input uses a matched accepted notice and an accessible denial record.

```sh
cat > /tmp/hh-notice-example.json <<'JSON'
{
  "period_start":"2025-05-01","period_end":"2025-05-30","claim_receipt":"2025-06-01",
  "claim_admission":"2025-05-01",
  "payment":{
    "hipps":"1FC11","fips":"01001","ccn":"017000","eligibility":"verified","quality":"met",
    "visit_lines":"2025-05-01/sn/16,2025-05-05/sn/16,2025-05-12/sn/16,2025-05-19/sn/16",
    "first_visit":"subsequent","period_class":"standard","span_days":"30",
    "claim_record":"2025-06-01/final","agency_record":"2025-06-01/ledger",
    "prior_payments":"1000000","prior_outliers":"47840"
  },
  "notice":{
    "ccn":"017000","admission":"2025-05-01","bill_type":"0329","mode":"accepted",
    "continuous_admission":true,"initial_visit_order_obtained":true,"initial_visit_completed":true,
    "receipt":"2025-05-07","record":"2025-05-08/accepted-FISS","decision":"denied",
    "decision_record":"2025-06-01/MAC"
  }
}
JSON
python3.11 scripts/home_health_notice.py --record /tmp/hh-notice-example.json \
  --cache "$PAYMENT_EVIDENCE_DIR" --as-of 2026-12-09
```

`--group-facts` accepts original grouper fields. Adding `--history-record` resolves timing and referral from the same dated claim history. Record identifiers represent reconciled single-patient evidence. An absent accepted notice is entered as `receipt: "unknown"` with `mode: "verified-purged"` only after a documented negative FISS match. A late decision may be `approved`, `denied`, `not-requested` or unresolved. For mixed LUPAs, `line_allocations` lists FISS cents in visit order and `allocation_record` identifies the dated reconciliation. The regression suite includes a complete correction dossier with a MAC calendar. Separately payable fee-schedule lines, an unverified adjustment/reopening, secondary coverage, sequestration and collection require additional settlement records. [History](home-health-history.md) · [HIPPS grouping](home-health-group.md)
