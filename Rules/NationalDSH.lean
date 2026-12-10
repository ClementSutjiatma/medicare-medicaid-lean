import Rules.NationalDSHData
import Rules.SourceTime

namespace Rules.NationalDSH

open Rules.SourceTime

structure Row where
  year : Nat
  ccn : String
  state : String
  inpatient : Nat
  ssi : Nat
  basisPoints : Nat
  dayThreshold : Nat
  percentThreshold : Nat
  byDays : Bool
  byPercentage : Bool
  published : Nat
  deriving Repr, DecidableEq

def qualifies (r : Row) := r.byDays || r.byPercentage

/-- The federal roster applies to all state rate years whose starting day falls in this federal year. -/
def rosterYear (first : EventDay) : Nat :=
  first.value / 10000 + (if first.value % 10000 ≥ 1001 then 1 else 0)

def publication : Nat → Option Nat
  | 2022 | 2023 | 2024 => some 20240405
  | 2025 => some 20240911
  | 2026 => some 20250930
  | _ => none

def lookup (first : EventDay) (cutoff : AccessDay) (ccn state : String) : Except String Row := do
  let validDay := fun (d : Nat) => Rules.Enrollment.validDate (d/10000) (d/100%100) (d%100)
  if !validDay first.value || !validDay cutoff.value then throw "Supply valid rate-year and access dates."
  if ccn.length != 6 || !ccn.toList.all Char.isDigit then throw "Supply the hospital's six-digit CCN including leading zeros."
  let year := rosterYear first
  let some published := publication year | throw "No registered CMS release covers this state rate-year start."
  if published > cutoff.value then throw "The national list had not been published by the evidence cutoff."
  let some (daysCut,percentCut) := Rules.NationalDSHData.thresholds year | throw "Missing national thresholds."
  let rows := (Rules.NationalDSHData.rows year).splitOn "\n"
  let some line := rows.find? (·.startsWith (ccn ++ "|")) | throw "The verified national release contains no row for this CCN."
  let [_,loc,admitted,ssi,ratio,flags] := line.splitOn "|" | throw "Invalid national row."
  if loc != state then throw "The supplied provider jurisdiction differs from the CMS row."
  let some ip := admitted.toNat? | throw "Invalid inpatient count."
  let some days := ssi.toNat? | throw "Invalid SSI count."
  let some bp := ratio.toNat? | throw "Invalid percentage."
  let some code := flags.toNat? | throw "Invalid selection flags."
  let byDays := code%2 == 1
  let byPct := code/2 == 1
  if code > 3 || byDays != (days ≥ daysCut) || byPct != (bp ≥ percentCut) then throw "CMS flags and thresholds disagree."
  return ⟨year,ccn,loc,ip,days,bp,daysCut,percentCut,byDays,byPct,published⟩

/-- The national roster also identifies hospitals in the territories. The funded-hospital calculation
here is limited to an independently established ordinary state/DC payment route. -/
def ordinaryPayer (payer : String) : Bool :=
  ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".splitOn " ").contains payer

theorem july_and_october_select_different_years :
    rosterYear ⟨20220701⟩ = 2022 ∧ rosterYear ⟨20220930⟩ = 2022 ∧ rosterYear ⟨20221001⟩ = 2023 := by decide

theorem first_three_lists_were_retroactive :
    publication 2022 = some 20240405 ∧ publication 2023 = some 20240405 ∧ publication 2024 = some 20240405 := by decide

theorem either_qualifying_measure (r : Row) (h : r.byPercentage = true) : qualifies r = true := by
  simp [qualifies, h]

end Rules.NationalDSH
