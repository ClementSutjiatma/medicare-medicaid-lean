import Rules.DSHAllotmentData
import Rules.SourceTime

namespace Rules.DSHAllotment

open Rules.SourceTime

def federalYear (day : EventDay) : Nat :=
  day.value / 10000 + (if day.value % 10000 ≥ 1001 then 1 else 0)

def statePublication (funding : EventDay) (abbr : String) : Option Published :=
  (publishedRows (federalYear funding)).find? (fun row => row.state == abbr)

/-- CMS subsequently confirmed that the federal FY2020 and FY2021 preliminary amounts
in the March 2022 release equal their finalized April 2023 amounts. -/
def priorFederal (funding : EventDay) (abbr : String) : Option Nat := do
  let fy := federalYear funding
  if fy < 2020 || fy > 2021 then none
  else return (← statePublication funding abbr).adjustedFederal

/-- FFCRA percentage-point increases, expressed in basis points, for otherwise eligible
payments within the FY2020–23 notice. FY2024 has a separate allotment edition. -/
def boost (paid : EventDay) : Option Nat :=
  if paid.value < 20191001 || paid.value ≥ 20231001 then none
  else if paid.value < 20200101 then some 0
  else if paid.value < 20230401 then some 620
  else if paid.value < 20230701 then some 500
  else some 250

structure FundingCheck where
  matchingBps : Nat
  federalNumerator : Nat
  federalRoom : Nat
  totalRoom : Nat
  fitsFederal : Bool
  fitsTotal : Bool
  deriving Repr, DecidableEq

/-- Single contemporaneous ordinary payment, compared against both ceilings. The matching
amount is an exact fraction of a cent (numerator / 10,000). -/
def checkFunding (funding paid : EventDay) (cutoff : AccessDay) (seen : Nat) (abbr : String)
    (qualifies : Bool) (totalPaid alreadyTotal alreadyFederal : Nat) : Except String FundingCheck := do
  let some published := statePublication funding abbr | throw "Missing published allotment for this state and year."
  let some rateIncrease := boost paid | throw "Payment date outside this notice."
  unless federalYear paid == federalYear funding && paid.value ≤ seen && seen ≤ cutoff.value do
    throw "Verify same-fiscal-year payment date, dated state ledger and reviewer access."
  let rate := published.regularFMAP + (if qualifies then rateIncrease else 0)
  let numerator := totalPaid * rate
  let federalCap := published.adjustedFederal * 100
  let totalCap := published.totalComputable * 100
  return ⟨rate,numerator,federalCap-alreadyFederal,totalCap-alreadyTotal,
    decide (alreadyFederal*10000 + numerator ≤ federalCap*10000),
    decide (alreadyTotal + totalPaid ≤ totalCap)⟩

structure Reduction where
  year : Nat
  start : Option Nat
  endDay : Option Nat
  nationalDollars : Nat
  deriving Repr, DecidableEq

/-- Prospective schedule enacted as of the statutory snapshot. A past projected
reduction does not establish that CMS allocated, deducted or recovered funds. -/
def reductionSchedule (snapshot funding : EventDay) : Option Reduction := Id.run do
  let year := federalYear funding
  if snapshot.value < 20241221 || year < 2025 || year > 2028 then return none
  let start := if snapshot.value < 20250315 then
      if year == 2025 then some 20250401 else if year ≤ 2027 then some ((year-1)*10000+1001) else none
    else if snapshot.value < 20251112 then
      if year ≥ 2026 then some ((year-1)*10000+1001) else none
    else if snapshot.value < 20260203 then
      if year == 2026 then some 20260131 else if year ≥ 2027 then some ((year-1)*10000+1001) else none
    else if year == 2028 then some 20271001 else none
  return some ⟨year,start,start.map (fun _ => year*10000+930),if start.isSome then 8000000000 else 0⟩

structure PeriodAmount where
  start : Nat
  endDay : Nat
  dollars : Nat
  deriving Repr, DecidableEq

def tennessee (snapshot funding : EventDay) : Option PeriodAmount :=
  if snapshot.value < 20241221 then none
  else if 20241001 ≤ funding.value && funding.value ≤ 20250930 then some ⟨20241001,20250930,53100000⟩
  else if snapshot.value ≥ 20251112 && 20251001 ≤ funding.value && funding.value ≤ 20260130 then
    some ⟨20251001,20260130,17748493⟩
  else if snapshot.value ≥ 20260203 && 20260131 ≤ funding.value && funding.value ≤ 20260930 then
    some ⟨20260131,20260930,35351507⟩
  else if snapshot.value ≥ 20260203 && 20261001 ≤ funding.value && funding.value ≤ 20270930 then
    some ⟨20261001,20270930,53100000⟩
  else none

/-- 42 CFR 447.294(e)(14)(iv) limits any one state's reduction. The allocation has
already been determined by CMS under the full federal group methodology. -/
def assignedQuarter (unreduced stateReduction : Nat) : Option Nat :=
  if stateReduction * 100 > unreduced * 90 || stateReduction > 800000000000 then none
  else some stateReduction

theorem october_changes_federal_fiscal_year :
    federalYear ⟨20260930⟩ = 2026 ∧ federalYear ⟨20261001⟩ = 2027 := by decide

theorem ffy2023_phased_match :
    boost ⟨20230331⟩ = some 620 ∧ boost ⟨20230401⟩ = some 500 ∧ boost ⟨20230701⟩ = some 250 := by decide

theorem tennessee_split_sums_to_annual : 17748493 + 35351507 = 53100000 := by decide

theorem amendment_removes_fy2027_national_cut :
    (reductionSchedule ⟨20260202⟩ ⟨20261001⟩).map Reduction.nationalDollars = some 8000000000 ∧
    (reductionSchedule ⟨20260203⟩ ⟨20261001⟩).map Reduction.nationalDollars = some 0 := by decide

end Rules.DSHAllotment
