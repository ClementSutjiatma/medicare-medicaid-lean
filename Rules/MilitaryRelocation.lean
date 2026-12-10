import Rules.SourceTime

namespace Rules.MilitaryRelocation

inductive Enrollment where | enrolled | eligibleWhenSlotBegins | neither deriving DecidableEq
inductive HomeCare where | receiving | waiting | both | neither deriving DecidableEq
inductive Slot where | pending | assessedApproved | deniedHearingOpen | deniedHearingExhausted | electiveRemoval
  deriving DecidableEq

def onList (care : HomeCare) : Bool := care == .waiting || care == .both

/-- §1902(yy)(1)(A),(C). Hypothetical waiver-group enrollment requires the defined waiting list. -/
def enrollmentAndCare (enrollment : Enrollment) (care : HomeCare) : Bool :=
  care != .neither && (enrollment == .enrolled || (enrollment == .eligibleWhenSlotBegins && onList care))

/-- Calendar anniversary, inclusive. The leap-day anniversary requires separate date evidence. -/
def formerMember (decision lastActive : Nat) : Option Bool := do
  let lastYear := lastActive / 10000
  let m := lastActive / 100 % 100
  let d := lastActive % 100
  if !Rules.Enrollment.validDate lastYear m d || lastActive > decision then none
  else if Rules.Enrollment.validDate (lastYear+1) m d then some (decide (decision ≤ lastActive + 10000))
  else if decision / 10000 == lastYear+1 && decision % 10000 == 228 then none
  else some (decide (decision < lastActive + 10000))

/-- After assessment at an available slot, a denial preserves the list while a hearing is available. -/
def federalListRequirement (slot : Slot) : Bool :=
  slot == .pending || slot == .deniedHearingOpen

theorem denialWithHearing : federalListRequirement .deniedHearingOpen = true ∧
    federalListRequirement .deniedHearingExhausted = false := by decide

theorem unenrolledNeedsList : enrollmentAndCare .eligibleWhenSlotBegins .receiving = false ∧
    enrollmentAndCare .eligibleWhenSlotBegins .waiting = true := by decide

theorem twelveMonthsIncludesAnniversary :
    formerMember 20301201 20291201 = some true ∧ formerMember 20301202 20291201 = some false := by decide

end Rules.MilitaryRelocation
