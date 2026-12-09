import Rules.Enrollment

namespace Rules.SourceTime

/-- YYYYMMDD civil days. Distinct types prevent using a legal event as a
substitute for evidence of access. The registry reader validates civil dates. -/
structure EventDay where
  value : Nat
  deriving DecidableEq, Repr
structure AccessDay where
  value : Nat
  deriving DecidableEq, Repr

structure Edition where
  effectiveFrom : Option EventDay
  effectiveUntil : Option EventDay
  reviewedFrom : EventDay
  reviewedUntil : EventDay
  accessibleBy : Option AccessDay
  deriving Repr

def legallyReviewed (e : Edition) (day : EventDay) : Bool :=
  e.reviewedFrom.value ≤ day.value && day.value < e.reviewedUntil.value &&
  e.effectiveFrom.all (fun d => d.value ≤ day.value) &&
  e.effectiveUntil.all (fun d => day.value < d.value)

def admissible (e : Edition) (event : EventDay) (cutoff : AccessDay) : Bool :=
  legallyReviewed e event && e.accessibleBy.any (fun known => known.value ≤ cutoff.value)

theorem unknown_access_withheld (e : Edition) (event : EventDay) (cutoff : AccessDay) :
    admissible { e with accessibleBy := none } event cutoff = false := by
  simp [admissible]

theorem future_access_withheld (e : Edition) (event : EventDay) (known cutoff : AccessDay)
    (later : cutoff.value < known.value) :
    admissible { e with accessibleBy := some known } event cutoff = false := by
  simp [admissible, Nat.not_le_of_gt later]

def eligiblePacket (requirements : List (Edition × EventDay)) (cutoff : AccessDay) : Bool :=
  !requirements.isEmpty && requirements.all (fun (e, day) => admissible e day cutoff)

theorem packet_requires_each_edition {requirements : List (Edition × EventDay)} {cutoff : AccessDay}
    (ready : eligiblePacket requirements cutoff = true) {row : Edition × EventDay}
    (required : row ∈ requirements) : admissible row.1 row.2 cutoff = true := by
  simp [eligiblePacket] at ready
  exact ready.2 row.1 row.2 required

def parseDate (s : String) : Option Nat := do
  let [ys, ms, ds] := s.splitOn "-" | none
  if ys.length != 4 || ms.length != 2 || ds.length != 2 then none else
    let y ← ys.toNat?
    let m ← ms.toNat?
    let d ← ds.toNat?
    if Rules.Enrollment.validDate y m d then some (10000*y + 100*m + d) else none

end Rules.SourceTime
