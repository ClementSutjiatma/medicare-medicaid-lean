import Lean.Data.Json
import Rules.MilitaryRelocation
import Rules.PartDLowIncome

open Lean Rules.MilitaryRelocation

private def day (s : String) : Except String Nat :=
  (Rules.SourceTime.parseDate s).elim (Except.error "Supply a valid civil date.") Except.ok

private def reviewRelocation (args : List String) : Except String Json := do
  let [_,y,m,d,cutoff,mode,record,origin,destination,relocated,member,lastDuty,status,care,
       resident,listAction,assistance] := args | throw "Supply the dated relocation and plan record."
  let decision ← day (y ++ "-" ++ m ++ "-" ++ d)
  let asOf ← day cutoff
  let move ← day relocated
  let [known,id] := record.splitOn "/" | throw "Supply a dated source identifier."
  let seen ← day known
  if id.trim.isEmpty || id == "unknown" || seen > asOf || move > decision || move < 20300101 ||
     decision < 20300101 || decision ≥ 20310101 then
    throw "Review the documented relocation and CY2030 decision at the independent evidence cutoff."
  if !["verified-record","prospective-stipulation"].contains mode || (mode == "verified-record" && seen < decision) then
    throw "An observed decision needs a record through that day. Prospective stipulations are separate."
  if Rules.PartDLowIncome.residence origin != .stateOrDC || Rules.PartDLowIncome.residence destination != .stateOrDC ||
      origin == destination then throw "This route requires a documented move between two different states or D.C."
  let eligibleMember ← match member with
    | "active-service-move" | "defined-dependent-moving-with-active-member" =>
      if lastDuty == "not-applicable" then pure true else throw "Resolve the inconsistent active-service dates."
    | "former-service-move" | "defined-dependent-moving-with-former-member" => do
      let last ← day lastDuty
      let some valid := formerMember decision last | throw "Resolve the former member's last duty date or calendar anniversary."
      pure valid
    | "outside-definition" => pure false
    | _ => throw "Verify the service-related relocation and any applicable dependent definition."
  let enrollmentEvidence ← match status with
    | "enrolled" => pure Enrollment.enrolled
    | "a10AiiVI-if-hcbs" => pure Enrollment.eligibleWhenSlotBegins
    | "neither" => pure Enrollment.neither
    | _ => throw "Establish original-state enrollment or the specific conditional waiver group."
  let services ← match care with
    | "receiving-defined-hcbs" => pure HomeCare.receiving
    | "on-defined-list" => pure HomeCare.waiting
    | "both" => pure HomeCare.both
    | "neither" => pure HomeCare.neither
    | _ => throw "Determine the services or qualifying capped waiting list at relocation."
  if !(eligibleMember && enrollmentAndCare enrollmentEvidence services) then
    return Json.mkObj [("status","outside_this_relocation_provision"),("evidence_mode",mode)]
  let residency := match resident with
    | "no-opt-out" => "treat-as-resident-of-origin-state"
    | "voluntary-opt-out" => "special-residency-treatment-declined"
    | _ => "unresolved"
  let evidence : Option Slot := match listAction with
    | "pending" => some .pending
    | "voluntary-removal" => some .electiveRemoval
    | "slot-assessed-approved" => some .assessedApproved
    | "slot-assessed-denied-hearing-open" => some .deniedHearingOpen
    | "slot-assessed-denied-hearing-exhausted" => some .deniedHearingExhausted
    | _ => none
  let waitlist := if !onList services then "no-qualifying-list-at-relocation" else
    match evidence with
    | none => "unresolved"
    | some slot => if federalListRequirement slot then "retain-on-list" else "federal-retention-requirement-ended"
  let payment := match assistance with
    | "furnished-covered-by-origin-available-and-guidance-satisfied" => "origin-plan-payment-provision-applies"
    | "unavailable-in-relocation-state" => "availability-condition-unsatisfied"
    | _ => "unresolved"
  return Json.mkObj [("status","statutory-conditions-reviewed"),("evidence_mode",mode),("origin_state",origin),
    ("relocation_state",destination),("residency_treatment",residency),("waiting_list_duty",waitlist),
    ("out_of_state_payment_condition",payment),("payment_amount",Json.null)]

def runMilitaryRelocation (args : List String) : IO Unit :=
  IO.println (match reviewRelocation args with
    | .ok result => result
    | .error reason => Json.mkObj [("status","unresolved"),("reason",reason)]).compress
