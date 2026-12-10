import Rules.DSHExpenditureData
import Rules.DSHAllotment

namespace Rules.DSHExpenditure

open Rules.SourceTime

structure Record where
  unit : String
  category : String
  sheet : String
  row : Nat
  total : Int
  federal : Int
  stateShare : Int
  medicaid : Option Int
  arra : Option Int
  bipp : Option Int
  covid : Option Int
  deriving Repr, DecidableEq

private def component (s : String) : Option (Option Int) :=
  if s.isEmpty then some none else some <$> s.toInt?

private def parse (s : String) : Option Record := do
  let [unit,category,sheet,row,total,federal,stateShare,medicaid,arra,bipp,covid] := s.splitOn "|" | none
  return ⟨unit,category,sheet,← row.toNat?,← total.toInt?,← federal.toInt?,← stateShare.toInt?,
    ← component medicaid,← component arra,← component bipp,← component covid⟩

def reported (period : EventDay) (unit category : String) : Option Record := do
  let key := unit ++ "|" ++ category ++ "|"
  let text := DSHExpenditureData.rows (DSHAllotment.federalYear period)
  let line ← (text.splitOn "\n").find? (fun s => s.startsWith key)
  parse line

/-- A missing detail column is distinct from a published zero. An available Medicaid breakdown
with its contemporary enhancement columns can be compared against the federal total. -/
def federalBreakdownResidual (r : Record) : Option Int := do
  let ordinary ← r.medicaid
  return r.federal - (ordinary + r.arra.getD 0 + r.bipp.getD 0 + r.covid.getD 0)

structure Screen where
  reportedFederal : Int
  displayedCeiling : Nat
  difference : Int
  above : Bool
  deriving Repr, DecidableEq

def compareDisplay (inpatient mental : Int) (displayedCeiling : Nat) : Screen :=
  let combined := inpatient + mental
  let difference := combined - displayedCeiling
  ⟨combined,displayedCeiling,difference,decide (difference > 0)⟩

/-- The report year can contain earlier-period adjustments. This returns a screening result;
it cannot decide how much was charged against the original federal allotment. -/
def screen (period : EventDay) (unit : String) : Option Screen := do
  let ceiling ← DSHAllotment.statePublication period unit
  let hospital ← reported period unit "inpatient"
  let mental ← reported period unit "mental"
  return compareDisplay hospital.federal mental.federal (ceiling.adjustedFederal * 100)

theorem signed_rows_reduce_reported_total :
    (compareDisplay (-310) 400 100).reportedFederal = 90 ∧ (compareDisplay (-310) 400 100).above = false := by decide

theorem equal_printed_amounts_do_not_trigger_screen (n : Nat) :
    (compareDisplay (n : Int) 0 n).above = false := by simp [compareDisplay]

theorem missing_federal_detail_stays_unknown (r : Record) :
    federalBreakdownResidual {r with medicaid := none} = none := by rfl

end Rules.DSHExpenditure
