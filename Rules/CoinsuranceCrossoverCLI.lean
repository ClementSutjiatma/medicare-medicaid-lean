import Rules.CoinsuranceCrossover
import Lean.Data.Json

open Rules.CoinsuranceCrossover Lean

private def num (s : String) : Except String Nat :=
  s.toNat?.elim (.error "Expected nonnegative cents or an integer.") .ok
private def opt (s : String) : Except String (Option Nat) :=
  if s == "unknown" then pure none else some <$> num s
private def day (s : String) : Except String Nat :=
  (Rules.SourceTime.parseDate s).elim (.error "Expected ISO civil date.") .ok
private def record (s : String) : Except String Rules.SourceTime.AccessDay := do
  let [d,id] := s.splitOn "/" | throw "Supply date/record-identifier."
  if id.isEmpty then throw "Supply record identifier."
  return ⟨← day d⟩

private def method : String → Except String (Method × String)
  | "ak-qmb-hospital-exception" => pure (.alaska,"ak")
  | "de-qmb-plan-crossover" => pure (.delaware,"de")
  | "de-qmb-outpatient-upl" => pure (.delawareUPL,"de")
  | "id-qmb-december-2015" => pure (.idaho,"id")
  | "nv-qmb-fee-limits" => pure (.nevada,"nv")
  | "nv-qmb-inpatient-psychiatric" => pure (.nevadaPsych,"nv")
  | "sd-qmb-drg-reconciliation" => pure (.sdInpatient,"sd")
  | "sd-qmb-snf-daily" => pure (.sdSnf,"sd")
  | "sd-qmb-office" => pure (.sdOffice,"sd")
  | _ => throw "Unknown crossover method."

private def service : String → Except String Service
  | "inpatient-hospital-A" => pure .hospitalA
  | "outpatient-hospital-B" => pure .hospitalB
  | "office-B" => pure .officeB
  | "verified-medicare-only-B" => pure .medicareOnlyB
  | "verified-no-established-rate-B" => pure .noPublishedRateB
  | "covered-SNF-A" => pure .snfA
  | "freestanding-psychiatric-A" => pure .psychiatricA
  | "verified-DRG-inpatient-A" => pure .drgA
  | _ => throw "Select a reviewed service and payer."

private def claimPacket (args : List String) : Except String Json := do
  let [id,y,m,d,sy,sm,sd,asOf,program,fromDay,toDay,elig,remit,basis,verified,kind,
      approved,paid,deductible,coinsurance,fee,age,bDay,observed] := args
    | throw "Supply both event dates, access cutoff and all claim facts."
  let (route,juris) ← method id
  let plus := program == juris ++ "-qmb-plus"
  let c : Claim := ⟨plus,plus || program == juris ++ "-qmb-only",⟨← day fromDay⟩,⟨← day toDay⟩,
    ← record elig,← record remit,← record basis,verified == "yes",← service kind,
    ← num approved,← num paid,← num deductible,← num coinsurance,← opt fee,← opt age,← opt bDay,← opt observed⟩
  let result ← settle route ⟨← day (y++"-"++m++"-"++d)⟩ ⟨← day (sy++"-"++sm++"-"++sd)⟩ ⟨← day asOf⟩ c
  return Json.mkObj [("status",if result.medicaid.isSome then "conditional_on_verified_claim" else "authority_reconciliation_required"),
    ("medicaid_cents",toJson result.medicaid),("beneficiary_medicare_sharing_cents",0),
    ("approved_plan_medicare_sharing_cents",toJson result.planAmount),("drg_state_instruction_cents",toJson result.stateRuleAmount),
    ("include_line_in_outpatient_upl",toJson result.outpatientUPLIncluded),("detail",toJson result.detail),
    ("observed_excess_cents",toJson (do let paid ← c.observed; let due ← result.medicaid; pure (paid - due) : Option Nat)),
    ("observed_shortfall_cents",toJson (do let paid ← c.observed; let due ← result.medicaid; pure (due - paid) : Option Nat))]

private def noticePacket (args : List String) : Except String Json := do
  let [_,y,m,d,cutoff,kind,allowed,share,paid,whenSeen,verified] := args | throw "Supply original processing day, cutoff, remittance and amounts."
  let processed ← day (y++"-"++m++"-"++d)
  let access ← day cutoff
  let seen ← record whenSeen
  if !(20190204 ≤ processed && processed ≤ 20211115 && 20220809 ≤ access &&
      processed ≤ seen.value && seen.value ≤ access && verified == "yes") then throw "Original processing day, publication cutoff or claim evidence outside the notice."
  if !(["inpatient-crossover","outpatient-crossover","other-claim"].contains kind) then throw "Unknown claim form."
  let matched := noticeMatch (kind != "other-claim") (← num allowed) (← num share) (← num paid)
  return Json.mkObj [("status","reported_cohort_comparison"),("matches_announced_reprocessing_criteria",toJson matched),
    ("individual_adjustment_verified",false),("additional_medicaid_payment_cents",Json.null),
    ("scheduled_remittance_dates",toJson ["2022-08-12","2022-08-19"])]

def runCoinsuranceCrossover (args : List String) : IO Unit := do
  let result := if args.head? == some "nv-hospital-crossover-reprocessing-2864" then noticePacket args else claimPacket args
  IO.println (match result with
    | .ok out => out
    | .error why => Json.mkObj [("status","unresolved"),("reason",toJson why)]).compress
