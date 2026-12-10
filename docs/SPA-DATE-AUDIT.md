# Four state-plan directory dates disagree with the approval letters

Four rows in the 16,808-row Medicaid state-plan amendment inventory record effective years of 0021, 0024 or 0221. On December 9, 2026, the same years appeared in the machine-readable effective-date fields of CMS’s live detail pages. Each linked CMS approval letter gives a different year. A retrospective lookup using the directory date alone could apply a benefit or payment method centuries before enactment. The comparison identifies a metadata defect. Its effect on any payment system, claim or beneficiary remains unknown. [Frozen directory](amendments.csv) · [Source hashes and observations](spa-date-evidence.json)

| Amendment and subject | Directory effective date, as recorded | Effective date in the approval letter | Approval date | Official records |
|---|---|---|---|---|
| West Virginia 21-0008, adult alternative-benefit-plan dental coverage | January 1, 0021 | January 1, 2021 | July 21, 2021 | [CMS detail](https://www.medicaid.gov/medicaid-spa/2021-07-22/110186) · [Approval packet](https://www.medicaid.gov/medicaid/spa/downloads/WV-21-0008.pdf) |
| Massachusetts 21-0028, psychiatric day treatment rates | July 1, 0221 | July 1, 2021 | December 17, 2021 | [CMS detail](https://www.medicaid.gov/medicaid-spa/2021-12-22/129061) · [Approval packet](https://www.medicaid.gov/Medicaid/spa/downloads/MA-21-0028) |
| Puerto Rico 23-0005, COVID-19 benefits and reimbursement | March 11, 0021 | March 11, 2021 | June 21, 2023 | [CMS detail](https://www.medicaid.gov/medicaid-spa/2023-06-21/149196) · [Approval packet](https://www.medicaid.gov/medicaid/spa/downloads/PR-23-0005.pdf) |
| Louisiana 24-0019, drug coverage during shortages | October 20, 0024 | October 20, 2024 | October 30, 2024 | [CMS detail](https://www.medicaid.gov/medicaid-spa/2024-10-31/171431) · [Approval packet](https://www.medicaid.gov/medicaid/spa/downloads/LA-24-0019.pdf) |

The West Virginia detail-page summary separately gives the correct year and describes the $1,000 annual dental benefit for adults in the Alternative Benefit Plan. Its directory identifier omits the signed packet’s “-A” suffix. The Puerto Rico approval letter explains the federal emergency authority for retroactive submission. It establishes the March 2021 legal start despite a June 2023 approval. Neither approval date establishes when a reviewer could obtain the packet or when the erroneous CMS field first appeared. [West Virginia listing](https://www.medicaid.gov/medicaid-spa/2021-07-22/110186) · [Puerto Rico decision letter, p. 2](https://www.medicaid.gov/medicaid/spa/downloads/PR-23-0005.pdf#page=2)

## Reproduce the audit

Use Python 3.11+, Poppler’s `pdftotext`, and a directory containing the eight hash-addressed CMS editions. Their URLs, SHA-256 hashes and dated access evidence are in the validation manifest. The project’s full verified cache contains all eight originals. A live HTML page can change while retaining its URL. Use the preserved edition for a historical replay. [Validation manifest](spa-date-evidence.json)

```sh
python3.11 scripts/spa_date_audit.py --cache ./payment-evidence --as-of 2026-12-09
python3.11 scripts/spa_date_audit.py --cache ./payment-evidence --as-of 2026-12-08 --audience public
python3.11 -m unittest checks.test_spa_date_audit
```

The first command verifies the frozen CSV and screens all 16,808 original effective-date fields for years earlier than 1965. Four meet that test and 14 say “No Effective Date.” The other 16,790 parse with years at or after the threshold. The check makes no inference about their accuracy. For each candidate it verifies and reads the CMS detail HTML and the decision sentence on page 2 of the signed packet. Output preserves the exact original CSV row alongside the structured CMS date and the legally effective date extracted from the letter. Exit 0 means the comparison completed, exit 2 means a required input could not be verified, and exit 3 means access had not been established by the cutoff. The second command returns exit 3 before reading the CSV or source files. `PAYMENT_EVIDENCE_CACHE` selects the cache for the optional full-source integration test.
