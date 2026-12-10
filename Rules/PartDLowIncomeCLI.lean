import Lean
import Rules.PartDLowIncome
import Rules.SourceTime

open Lean Rules.PartDLowIncome

namespace PartDLISCLI

private def pending (reason : String) : Json := Json.mkObj [("status","unresolved"),("reason",toJson reason)]

private def numeric (raw : String) : Except String (Option Nat) := do
  if raw == "unknown" then return none
  let some n := raw.toNat? | throw "Use whole cents or unknown."
  return some n

private def civil (value : String) : Except String Nat :=
  match Rules.SourceTime.parseDate value with
  | some d => .ok d
  | none => .error "Supply a valid YYYY-MM-DD date."

private def available (value : String) (cutoff : Nat) (earliest : Nat := 0) : Except String Bool := do
  if value == "unknown" then return false
  let [when, identifier] := value.splitOn "/" | throw "Supply YYYY-MM-DD/record-id or unknown."
  let day ← civil when
  return !identifier.trim.isEmpty && identifier != "unknown" && earliest ≤ day && day ≤ cutoff

private def residenceDecision (code : String) : Option Json :=
  match residence code with
  | .stateOrDC => none
  | .unknown => some (pending "Establish residence for the event in the dated evidence, using a jurisdiction postal code.")
  | .territory => some (Json.mkObj [("status","territorial_plan_review"),
      ("ordinary_part_d_lis_eligible_by_residence",false),
      ("reason","Review the territorial assistance plan and its individual eligibility and coverage terms.")])

private def financial (p : Parameters) (args : List String) (cutoff : Nat) : Except String Json := do
  let [record,route,household,income,poverty,resources,code] := args | throw "Supply the applicant financial record."
  if !(← available record cutoff) then return pending "A dated financial and residence record is required."
  if let some result := residenceDecision code then return result
  if route != "application" then
    return pending "A dated application-route record for this determination is required. Deemed beneficiaries use a different route."
  if !["single","married-living-together"].contains household then return pending "Establish the applicable household limit."
  let some i ← numeric income | return pending "Countable annual income is required."
  let some f ← numeric poverty | return pending "The annual household poverty line is required."
  let some r ← numeric resources | return pending "Countable resources after applicable exclusions are required."
  let married := household == "married-living-together"
  let some (incomeOK, assetsOK) := financialTests p married i f r | return pending "The applicable poverty line must be positive."
  return Json.mkObj [("status","financial_tests_evaluated"),("income_test_met",toJson incomeOK),
    ("resource_test_met",toJson assetsOK),("both_financial_tests_met",toJson (incomeOK && assetsOK)),
    ("resource_limit_cents",toJson (if married then p.marriedResourceLimit else p.singleResourceLimit))]

private def dispensing (p : Parameters) (args : List String) (event cutoff : Nat) : Except String Json := do
  let [claim,determination,period,ordinary,level,kind,phase,plan,code] := args | throw "Supply the dispensing and full-subsidy evidence."
  if !(← available claim cutoff event) then return pending "A dated dispensing and residence record is required."
  if let some result := residenceDecision code then return result
  if !(← available determination cutoff) then
    return pending "Both the dispensing record and evidence of the monthly subsidy status are required."
  let some month := period.toNat? | return pending "Supply the established eligibility month as YYYYMM."
  if month != event / 100 || ordinary != "covered-single-phase" then
    return pending "Verify the subsidy month and a covered, single-phase Part D dispensing event."
  let tier ← match level with
    | "full-dual-institutional" | "full-dual-qualifying-hcbs" => pure (some Tier.noCopayment)
    | "full-dual-at-or-below-100" => pure (some Tier.lower)
    | "full-dual-above-100" | "qmb-only" | "slmb-only" | "qi" | "ssi-only" | "awarded-non-full-dual" => pure (some Tier.standard)
    | "unknown" | "not-established" => pure none
    | _ => throw "Unrecognized subsidy tier."
  let some t := tier | return pending "A verified full-subsidy category is required."
  let drug ← match kind with
    | "generic" => pure (some Drug.generic) | "preferred-multisource" => pure (some Drug.preferredMultisource)
    | "351k-biological" => pure (some Drug.qualifyingBiosimilar) | "other" => pure (some Drug.other)
    | "unknown" => pure none | _ => throw "Unrecognized drug class."
  let some d := drug | return pending "Verify the dispensed drug class."
  if !["below","catastrophic"].contains phase then return pending "Allocate a straddling claim or establish a single benefit phase."
  let some amount ← numeric plan | return pending "Supply the plan liability after other applicable benefits."
  if phase == "catastrophic" && amount != 0 then return pending "A positive ordinary liability conflicts with the post-2023 catastrophic benefit."
  let cost := price p t d (phase == "catastrophic") amount
  return Json.mkObj [("status","priced"),("full_lis_deductible_cents",0),("statutory_copayment_ceiling_cents",toJson (ceiling p t d (phase == "catastrophic"))),
    ("beneficiary_cents",toJson cost.member),("low_income_cost_sharing_subsidy_cents",toJson cost.subsidy)]

def run (args : List String) : Except String Json := do
  let method :: year :: month :: day :: asOf :: rest := args | throw "Supply event dates and the review cutoff."
  let event ← civil (String.intercalate "-" [year,month,day])
  let cutoff ← civil asOf
  if method == "medicare-partd-lis-2027-table-comparison" then
    let [household,resources] := rest | throw "Supply the household type and resources before the stated burial exclusion."
    if event / 10000 != 2027 || !["single","married-living-together"].contains household then
      return pending "This textual comparison uses the 2027 columns and their stated household categories."
    let some amount ← numeric resources | return pending "Supply the hypothetical resource amount."
    let (variant, labeled) := compareTable2 (household == "married-living-together") amount
    return Json.mkObj [("status","textual_comparison"),("cy2026_url_table2_within_limit",toJson variant),
      ("cy2027_url_table2_within_limit",toJson labeled)]
  let some p := parameters (event / 10000) | return pending "No reviewed plan-year parameters."
  if method == "medicare-partd-lis-financial-tests" then
    return ← financial p (if rest.length == 6 then rest ++ ["unknown"] else rest) cutoff
  return ← dispensing p (if rest.length == 8 then rest ++ ["unknown"] else rest) event cutoff

end PartDLISCLI

def runPartDLowIncome (args : List String) : IO Unit := do
  match PartDLISCLI.run args with
  | .ok result => IO.println result.compress
  | .error msg => throw <| IO.userError msg
