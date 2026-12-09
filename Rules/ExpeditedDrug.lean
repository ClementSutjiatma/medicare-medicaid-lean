namespace Rules.ExpeditedDrug

inductive Edition where | original2009 | modern deriving BEq, DecidableEq, Repr

/-- All numeric times are elapsed minutes since request receipt. The calendar boundary
is midnight after day 14 in the documented local clock. Absolute-hour limits run
from the earlier of the statement and the applicable boundary. -/
def outsideLimit (edition : Edition) (exception : Bool) (statement : Option Nat)
    (endDay14 : Nat) : Option Nat :=
  if !exception then some 1440
  else match edition, statement with
    | .modern, some time => some (min time endDay14 + 1440)
    | .modern, none => some (endDay14 + 1440)
    | .original2009, some time => some (time + 1440)
    | .original2009, none => none

inductive Timeliness where | within | open | missed deriving BEq, DecidableEq, Repr

def assess (deadline reviewedThrough : Nat) (event : Option Nat) : Timeliness :=
  match event with
  | some time => if time ≤ deadline then .within else .missed
  | none => if reviewedThrough > deadline then .missed else .open

def favorableReview (deadline decision : Nat) : Bool :=
  deadline < decision && decision < deadline + 1440

theorem modern_missing_statement (boundary : Nat) :
    outsideLimit .modern true none boundary = some (boundary + 1440) := rfl

theorem exact_forwarding_boundary (time through : Nat) :
    assess (time + 1440) through (some (time + 1440)) = .within := by simp [assess]

theorem no_full_extra_day (limit : Nat) : favorableReview limit (limit + 1440) = false := by
  simp [favorableReview]

end Rules.ExpeditedDrug
