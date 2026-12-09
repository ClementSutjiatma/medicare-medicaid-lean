import Rules
open Rules

def main : IO Unit := do
  IO.println s!"North Dakota ASD waiver, age 18 on Oct 31 / Nov 1 2025: {repr (NorthDakota.autismWaiverAge 2025 10 31 18)} / {repr (NorthDakota.autismWaiverAge 2025 11 1 18)}"
  let prior : Medicare.Benefits := ⟨60, 0, 0⟩
  IO.println s!"Jan 2 readmission after a two-day gap: regulatory model = {repr (Medicare.hospitalTier (Medicare.atReadmission prior 2) false)}, calendar-year interpretation = {repr (Medicare.hospitalTier (Medicare.atReadmissionByCalendar prior 2025 2026) false)}"
  IO.println s!"Medicare reserve days, charge equals coinsurance: daily charge below threshold = {Medicare.chargeBelowReserveCoinsurance 20000 80000}, deemed opt-out on average for one day = {repr (Medicare.averageDeemedOptOut 20000 80000 1)}"
  IO.println s!"Medicaid, ordinary notice / confirmed death, minimum days: {Medicaid.minimumNoticeDays {}} / {Medicaid.minimumNoticeDays {deathConfirmed := true}}"
  IO.println s!"Medicaid clean-claim cohort of 201: 180 paid by day 30, 200 by day 90: {repr (Medicaid.timely 201 180 200)}"
  IO.println s!"New York Medicaid, documented 2025 waiver, sixth-birthday month: {repr (ChildCoverage.newYork2025 {birthMonth := 100, effectiveEnrollmentMonth := 148, evaluationMonth := 172})}"
  IO.println s!"Minnesota child aged 23 months in CMS December 2023 table, percent FPL: {repr (States.incomeLimit20231201 .Minnesota (.child 23))}"
  IO.println s!"Alabama FY2027 baseline matching rates, basis points: {repr (States.matchingRates .Alabama 2026 ⟨9, by decide⟩)}"
