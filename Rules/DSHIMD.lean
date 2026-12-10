import Rules.DSHIMDData
import Rules.DSHExpenditure

namespace Rules.DSHIMD

open Rules.SourceTime

structure Limit where
  state : String
  inspectionPage : Nat
  inpatient1995 : Nat
  mental1995 : Nat
  combined1995 : Nat
  printedShareBP : Nat
  federalAllotment : Nat
  enhancedFMAP : Nat
  totalAllotment : Nat
  percentageTimesAllotment : Nat
  totalLimit : Nat
  federalLimit : Nat
  deriving Repr, DecidableEq

private def decode (line : String) : Option Limit := do
  let [st,p,b,c,d,e,f,g,h,i,j,k] := line.splitOn "|" | none
  return ⟨st,← p.toNat?,← b.toNat?,← c.toNat?,← d.toNat?,← e.toNat?,← f.toNat?,
    ← g.toNat?,← h.toNat?,← i.toNat?,← j.toNat?,← k.toNat?⟩

/-- Whole dollars from CMS addenda 5–8. Preserve the published federal result even when
multiplying individually rounded columns would change the rounded federal dollars. -/
def published (period : EventDay) (state : String) : Option Limit := do
  let rows := DSHIMDData.rows (DSHAllotment.federalYear period)
  let line ← (rows.splitOn "\n").find? (fun x => x.startsWith (state ++ "|"))
  decode line

/-- CMS takes the lesser total-computable limb, irrespective of the payment quarter FMAP. -/
def totalCeiling (mental1995 percentageTimesAllotment : Nat) := min mental1995 percentageTimesAllotment

structure Comparison where
  report : DSHExpenditure.Record
  limit : Limit
  totalDifference : Int
  federalDifference : Int
  deriving Repr, DecidableEq

/-- Expenditures can be adjusted in later fiscal years. Preserve the cash-report differences
against the displayed ceiling in cents pending original allotment-year attribution. -/
def compare (reportYear : EventDay) (state : String) : Option Comparison := do
  let r ← DSHExpenditure.reported reportYear state "mental"
  let c ← published reportYear state
  return ⟨r,c,r.total - (c.totalLimit*100 : Nat),r.federal - (c.federalLimit*100 : Nat)⟩

theorem published_limbs_bound_total (historic annual : Nat) :
    totalCeiling historic annual ≤ historic ∧ totalCeiling historic annual ≤ annual := by
  exact ⟨Nat.min_le_left _ _,Nat.min_le_right _ _⟩

theorem no_1995_mental_spending_zeroes_ceiling (annual : Nat) :
    totalCeiling 0 annual = 0 := by simp [totalCeiling]

end Rules.DSHIMD
