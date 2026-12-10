import Rules.SourceTime

namespace Rules.InterstateProvider

/-- Three outcomes preserve partial files. A known disqualifier settles a conjunction. -/
inductive Finding where | met | failed | unknown deriving DecidableEq

def allFacts (facts : List Finding) : Finding :=
  if facts.contains .failed then .failed else if facts.contains .unknown then .unknown else .met

def eitherRoute (medicare homeMedicaid : Finding) : Finding :=
  if medicare == .met || homeMedicaid == .met then .met
  else if medicare == .failed && homeMedicaid == .failed then .failed else .unknown

/-- Each pathway requires its own agency's limited-risk determination, completed
screening and enrollment. Facts from the two pathways cannot be combined. -/
def screening (limited screened enrolled : Finding) := allFacts [limited, screened, enrolled]

def qualifiedProvider (differentStates medicare homeMedicaid federalClear stateClear terminationClear : Finding) :=
  allFacts [differentStates, eitherRoute medicare homeMedicaid, federalClear, stateClear, terminationClear]

def qualifiedIndividual (age : Option Nat) (enrolled : Finding) :=
  allFacts [match age with
            | none => .unknown
            | some n => if n < 21 then .met else .failed, enrolled]

/-- Five calendar years from verified enrollment. Leave a February 29 end-date
convention open only when the decision falls on the disputed boundary. -/
def withinFiveYears (start decision : Nat) : Option Bool := do
  let y := start / 10000
  let m := start / 100 % 100
  let d := start % 100
  if !Rules.Enrollment.validDate y m d || start > decision then none
  else if m == 2 && d == 29 && !Rules.Enrollment.validDate (y+5) m d &&
          decision == (y+5)*10000+228 then none
  else some (decide (decision < start+50000))

theorem incompleteRoutesDoNotCombine :
    eitherRoute (screening .met .failed .met) (screening .failed .met .met) = .failed := by decide

theorem exclusionControlsIndependentRoutes (a b : Finding) :
    qualifiedProvider .met a b .failed .unknown .met = .failed := by cases a <;> cases b <;> decide

theorem childBoundary : qualifiedIndividual (some 20) .met = .met ∧
    qualifiedIndividual (some 21) .met = .failed := by decide

theorem fiveYearBoundary : withinFiveYears 20290203 20340202 = some true ∧
    withinFiveYears 20290203 20340203 = some false := by decide

end Rules.InterstateProvider
