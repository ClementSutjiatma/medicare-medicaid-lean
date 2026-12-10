# Medicare Part A skilled nursing transfer

For a single qualifying inpatient hospital stay, the formal admission day counts toward the minimum three consecutive inpatient days. The physical discharge day is excluded. The ordinary transfer window extends through day 30 following discharge. The model assumes skilled care starts at admission to the participating SNF. The inputs distinguish formal inpatient admission from arrival for emergency treatment or observation. [SSA §1861(i)](https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partE-sec1395x.pdf) · [42 CFR §409.30](https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol2/pdf/CFR-2024-title42-vol2-sec409-30.pdf) · [CMS Pub. 100-02, ch. 8 §§20.1 and 20.2.1](https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/Downloads/bp102c08pdf.pdf)

An October 28 inpatient admission and October 31 discharge supply three days. Skilled care beginning November 30 falls on day 30. December 1 falls on day 31. The three dates select reviewed Q4 2024 editions independently of the audience cutoff.

```sh
python3 scripts/payment_review.py replay medicare-snf-ordinary-transfer --as-of 2026-12-09
```

Set `ordinary_facts=yes` after confirming Part A entitlement at discharge, domestic continuous medically necessary inpatient care, a participating SNF, qualifying related skilled care starting on the admission day and an ordinary initial transfer. Waiver cases, deferred care exceptions, multiple hospitals, interrupted stays and uncertain evidence require further review. The result establishes the timing component. Eligibility for other reasons, patient liability and facility payment require additional decisions. [Lean definition](../../Rules/SkilledNursing.lean) · [Historical registry](skilled-nursing.json)
