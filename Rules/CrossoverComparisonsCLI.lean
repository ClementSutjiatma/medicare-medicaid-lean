import Rules.CrossoverComparisons
import Lean.Data.Json
open Rules.CrossoverComparisons Lean

private def num (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents.") .ok
private def opt (s : String) : Except String (Option Nat) := if s == "unknown" then pure none else some <$> num s
private def day (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected civil date.") .ok
private def seen (s : String) : Except String Rules.SourceTime.AccessDay := do
  let [d,id] := s.splitOn "/" | throw "Use date/record-identifier."
  if id.isEmpty then throw "Record identifier is required."
  return ⟨← day d⟩
private def selectState : String → Except String (Rules.CrossoverComparisons.State × String)
  | "ks-qmb-spa17-012" => pure (.ks,"ks")
  | "ms-qmb-part-a-b-sharing" => pure (.ms,"ms")
  | "nh-qmb-form-and-facility" => pure (.nh,"nh")
  | "sc-qmb-august-2011-processing" => pure (.sc2011,"sc")
  | "sc-qmb-comparison-base" => pure (.sc,"sc")
  | _ => throw "Unknown jurisdiction method."
private def selectClass : String → Except String Class
  | "assigned-office-B" => pure .office
  | "hospital-inpatient-A" => pure .inpatient
  | "nursing-facility-A" => pure .snf
  | "hospice-A" => pure .hospice
  | "home-health-A-verified-fiscal-year-limit-exhausted" => pure .homeHealthExhausted
  | "home-health-A" => pure .homeHealth
  | "confirmed-medicare-only-B" => pure .medicareOnly
  | "hospital-outpatient-UB04-B" => pure .partBFacility
  | _ => throw "Unverified service."
private def packet (args : List String) : Except String Json := do
  let [id,y,m,d,py,pm,pd,asOf,program,start,finish,membership,eomb,rate,verified,cls,allowed,paid,ded,coins,fee,observed] := args
    | throw "Supply service, processing, review and case evidence."
  let (st,jur) ← selectState id
  let f : Facts := ⟨program == jur ++ "-qmb-plus" || program == jur ++ "-qmb-only",verified == "yes",
    ⟨← day start⟩,⟨← day finish⟩,← seen membership,← seen eomb,← seen rate,
    ← selectClass cls,← num allowed,← num paid,← num ded,← num coins,← opt fee,← opt observed⟩
  let r ← calculate st ⟨← day (y++"-"++m++"-"++d)⟩ ⟨← day (py++"-"++pm++"-"++pd)⟩ ⟨← day asOf⟩ f
  return Json.mkObj [("status",if r.amount.isSome then "conditional_on_verified_claim" else "authority_reconciliation_required"),
    ("medicaid_cents",toJson r.amount),("beneficiary_medicare_sharing_cents",0),
    ("nh_form_notice_cents",toJson r.first),("nh_general_manual_cents",toJson r.second),("detail",toJson r.detail),
    ("observed_excess_cents",toJson (do let x ← f.observed; let a ← r.amount; pure (x-a) : Option Nat)),
    ("observed_shortfall_cents",toJson (do let x ← f.observed; let a ← r.amount; pure (a-x) : Option Nat))]
def runCrossoverComparisons (args : List String) : IO Unit :=
  IO.println (match packet args with | .ok r => r | .error s => Json.mkObj [("status","unresolved"),("reason",toJson s)]).compress
