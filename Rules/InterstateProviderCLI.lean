import Lean.Data.Json
import Rules.InterstateProvider
import Rules.PartDLowIncome

open Lean Rules.InterstateProvider

private def readDay (s : String) : Except String Nat :=
  (Rules.SourceTime.parseDate s).elim (.error "Supply a valid civil date.") .ok

private def fact (s : String) : Except String Finding := match s with
  | "yes" => .ok .met | "no" => .ok .failed | "unknown" => .ok .unknown
  | _ => .error "Supply yes, no or unknown for each documented fact."

private def route (s : String) : Except String Finding := do
  let [limited,screened,enrolled] := s.splitOn "/" | throw "Supply each pathway's limited-risk, screening and enrollment findings."
  return screening (← fact limited) (← fact screened) (← fact enrolled)

private def label (f : Finding) : String := match f with
  | .met => "conditions-met" | .failed => "outside-this-provision" | .unknown => "unresolved"

private def termStatus (start action : String) (decision : Nat) : Except String String := do
  if start == "unknown" then return "actual-enrollment-unresolved"
  if start == "not-enrolled" then
    if action != "not-applicable" then throw "Reconcile actual enrollment and the intervening action."
    return "five-year-term-not-triggered"
  let began ← readDay start
  if began < 20290203 || began > decision then throw "Verify the dated enrollment through this process."
  let active := withinFiveYears began decision
  if action != "none-through-decision" && action != "unknown" then
    let [kind,date] := action.splitOn "@" | throw "Supply the termination or exclusion date."
    let event ← readDay date
    if !(["terminated","excluded"].contains kind) || event < began || event > decision then
      throw "Reconcile the intervening action with the enrolled provider's dated record."
    if withinFiveYears began event == some true then return "ended-during-term-" ++ kind
    if withinFiveYears began event == none then return "calendar-boundary-unresolved"
  match active with
  | none => return "calendar-boundary-unresolved"
  | some false => return "five-year-term-elapsed"
  | some true => return if action == "unknown" then "continuation-unresolved" else "within-five-year-term"

private def reviewInterstateProvider (args : List String) : Except String Json := do
  let [_,y,m,d,cutoff,mode,record,home,payer,medicare,medicaid,
       federal,state,termination,age,member,activity,requirements,start,action] := args
    | throw "Supply the interstate enrollment, child and participation evidence."
  let decision ← readDay (y ++ "-" ++ m ++ "-" ++ d)
  let asOf ← readDay cutoff
  let [observed,id] := record.splitOn "/" | throw "Supply a dated case evidence identifier."
  let seen ← readDay observed
  if id.trim.isEmpty || id == "unknown" || seen > asOf || decision < 20290203 || decision ≥ 20350203 then
    throw "Check the source cutoff and the reviewed decision interval."
  if !["verified-record","prospective-stipulation"].contains mode || (mode == "verified-record" && seen < decision) then
    throw "Observed facts need a record through the decision day. Mark future assumptions as a stipulation."
  let origin := Rules.PartDLowIncome.residence home
  let destination := Rules.PartDLowIncome.residence payer
  let interstate := if origin == .territory || destination == .territory then Finding.failed
    else if origin == .unknown || destination == .unknown then .unknown
    else if home != payer then .met else .failed
  let ageAtDecision ← if age == "unknown" then pure none else do
    let some n := age.toNat? | throw "Supply documented age at the enrollment decision."
    pure (some n)
  let provider := qualifiedProvider interstate (← route medicare) (← route medicaid)
      (← fact federal) (← fact state) (← fact termination)
  let individual := qualifiedIndividual ageAtDecision (← fact member)
  let purpose ← match activity with
    | "furnish" | "order" | "prescribe" | "refer" | "certify-eligibility" => pure Finding.met
    | "other" => pure .failed | "unknown" => pure .unknown | _ => throw "Supply a defined provider activity."
  let combined := allFacts [provider,individual,purpose]
  let requirement ← match requirements with
    | "minimum-necessary" => pure "within-documented-minimum"
    | "exceeds-documented-minimum" => pure "exceeds-statutory-ceiling-review"
    | "unknown" => pure "unresolved"
    | _ => throw "Document the minimum information necessary for payment and any Secretary-specified fields."
  let term ← termStatus start action decision
  return Json.mkObj [("status", "statutory-enrollment-review"),("evidence_mode",mode),
    ("provider_conditions",label provider),("individual_conditions",label individual),
    ("streamlined_route_for_this_activity",label combined),
    ("screening_requirement",if combined == .met then requirement else "unassessed-for-this-activity"),
    ("documented_enrollment_term",term),("claim_payment",Json.null)]

def runInterstateProvider (args : List String) : IO Unit :=
  IO.println (match reviewInterstateProvider args with
    | .ok r => r
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]).compress
