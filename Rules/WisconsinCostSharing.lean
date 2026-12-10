import Rules.SourceTime

namespace Rules.WisconsinCostSharing

/-- Wisconsin's 2020 table uses upper-inclusive income bands.
    The caller supplies comparable assistance-group income and 100% FPL. -/
def incomeLimit (income poverty : Nat) : Option Nat := do
  if poverty == 0 then none else
    let bands := [0, 2600, 5300, 7900, 10600, 13200, 15900, 18600, 21200, 23900]
    let index := (2 * income - 1) / poverty
    return bands[index]?.getD 26500

inductive Coverage where
  | ordinary (income poverty : Nat)
  | waiverB (waiverCost : Nat)
  | ssi
  | exempt
  | outside
  deriving DecidableEq, Repr

def individualLimit : Coverage → Option Nat
  | .ordinary i p => incomeLimit i p
  | .waiverB n => some (if n < 2700 then 0 else 2600)
  | .ssi => some 2600
  | .exempt => some 0
  | .outside => none

/-- Two cap-subject spouses use the lower tier unless the SSI Medicaid exception
    applies. SSI Medicaid is distinct from an income-tested SSI-related group. -/
def memberLimit (member spouse : Coverage) : Option Nat := do
  let own ← individualLimit member
  match member, spouse with
  | .exempt, _ => return 0
  | _, .outside | _, .exempt => return own
  | .ssi, .ssi => return own / 2
  | .ssi, _ | _, .ssi => return own
  | _, _ => return min own (← individualLimit spouse) / 2

inductive Gate where | yes | no | unknown deriving DecidableEq, Repr

/-- This is only the special $8 facility copay. A false necessary condition settles
    that charge even when another condition is unknown. -/
def emergencyCopay (conditions : List Gate) (room : Option Nat) : Option Nat :=
  if conditions.contains .no || room == some 0 then some 0
  else if conditions.contains .unknown then none
  else room.map (min 800)

structure RefundRecord where
  deducted : Option Nat
  restored : Option Nat
  collected : Option Nat
  returned : Option Nat
  deductedByDeadline : Option Nat
  restoredByDeadline : Option Nat

def balance (charged credited : Option Nat) : Option Nat := do
  return (← charged) - (← credited)

def consistent (low high : Option Nat) : Bool :=
  match low, high with
  | some a, some b => a ≤ b
  | _, _ => true

def validRefund (r : RefundRecord) : Bool :=
  consistent r.restored r.deducted && consistent r.returned r.collected &&
    consistent r.deductedByDeadline r.deducted && consistent r.restoredByDeadline r.restored &&
    consistent r.restoredByDeadline r.deductedByDeadline

theorem ineligible_visit (required : List Gate) (fails : Gate.no ∈ required) (r : Option Nat) :
    emergencyCopay required r = some 0 := by simp [emergencyCopay, fails]

theorem preexisting_full_refund (amount : Nat) : balance (some amount) (some amount) = some 0 := by
  simp [balance]

example : incomeLimit 100001 100000 = some 5300 := by decide
example : memberLimit (.waiverB 2699) (.waiverB 2700) = some 0 := by decide
end Rules.WisconsinCostSharing
