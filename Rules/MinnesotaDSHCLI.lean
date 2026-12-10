import Lean.Data.Json
import Rules.MinnesotaDSH
open Lean Rules.SourceTime Rules.MinnesotaDSH

private def date (s : String) := (parseDate s).elim (Except.error "Supply a valid calendar date.") Except.ok
private def number (s : String) := s.toNat?.elim (Except.error "Supply nonnegative integer amounts, rates or counts.") Except.ok
private def yes (s : String) : Except String Bool := match s with
  | "yes" => pure true | "no" => pure false | _ => throw "Resolve each factual classification."
private def receipt (r : String) : Except String Nat := do
  let [day,id] := r.splitOn "/" | throw "Supply an evidence date and identifier."
  if id.isEmpty then throw "Missing evidence identifier."
  date day
private def members (s : String) : Except String (List Basis) := do
  let mut result := []
  let mut ids := []
  for item in s.splitOn "," do
    let [id,amount] := item.splitOn "@" | throw "Supply uniquely identified statewide hospital basis amounts."
    if id.isEmpty || ids.contains id then throw "Duplicate or empty statewide hospital identifier."
    if !specialHospitals.contains id && !id.startsWith "other-" then throw "Identify each named hospital or use a unique other-hospital key."
    ids := id :: ids
    result := ⟨id,← number amount⟩ :: result
  return result

private def calculate (kind : String) (args : List String) : Except String Json := do
  let y::m::d::cutoff::obs::hist::peds::md::days::high::localFacility::checked::record::rest := args
    | throw "Supply a service date, reviewer cutoff, qualified hospital facts and evidence."
  let service := EventDay.mk (← date (y++"-"++m++"-"++d))
  let seen ← receipt record
  if seen < service.value || seen > (← date cutoff) || checked != "verified" then
    throw "Complete dated program, fiscal, hospital, identity and payment-rate verification is required."
  let h := Hospital.mk (← number obs) (← yes hist) (← yes peds) (← number md) (← number days) (← yes high) (← yes localFacility)
  if kind == "care" then
    let [ord,opt,statewide,paidEligible,ip,op,hr,fr,fmap] := rest | throw "Supply MinnesotaCare classifications and residual ledgers."
    if !careWindow service || statewide != "all-other-obligations-reserved" || paidEligible != "verified-qualified-minnesotacare-ffs" then
      throw "Verify the reviewed edition, MinnesotaCare FFS non-Medicaid payments and statewide priority reservations."
    let x ← minnesotaCare h (← yes ord) (← yes opt) (← number ip) (← number op) (← number hr) (← number fr) (← number fmap)
    return Json.mkObj [("status","conditional_minnesotacare_priority"),("qualified_minimum",toJson (minimum h)),
      ("recognized_inpatient_cents",toJson x.inpatient),("recognized_outpatient_cents",toJson x.outpatient),
      ("corresponding_federal_charge_cent_numerator",toJson x.federalNumerator),("federal_charge_cent_denominator",toJson 10000),
      ("observed_reimbursement_cents",Json.null)]
  let [target,mode,ledger,fullRoster,raw,availability,hr,matched,i1,i2,asof] := rest | throw "Supply roster, period funding, caps and settlements."
  if !temporaryWindow service || fullRoster != "verified-complete" then throw "Verify complete, eligible, unduplicated statewide pool members and dates."
  let num1 ← number i1
  let num2 ← number i2
  let assessment ← date asof
  if assessment < service.value || seen < assessment then throw "Assessment and subsequent evidence must be separately dated."
  let cc := kind == "coordinated"
  if cc then
    if mode != "quarterly" || ledger != "contracted-cy2008-gamc-ffs" || num1 + num2 != 0 then
      throw "The contracted pool uses verified quarter funding and CY2008 GAMC FFS weights."
  else
    if ledger != "noncontracted-priced-qualified-uninsured" || !["interim","final"].contains mode then
      throw "Verify qualified noncontractors and eligible uninsured claims priced without Supplement 1 §15.23."
    if mode == "interim" && num1 + num2 != 0 then throw "Evaluate an interim calculation before final reconciliation."
    if mode == "final" && assessment < 20110301 then throw "A completed final distribution needs the entire service period."
  let x ← pool cc target h (← members raw) (← number availability) (← number hr) (← number matched) num1 num2
  let fits := x.fitsHospital && x.fitsFederal
  return Json.mkObj [("status",toJson (if fits then "conditional_plan_distribution" else "unresolved_cap_allocation")),
    ("pool_share_cent_numerator",toJson x.numerator),("denominator",toJson x.denominator),
    ("fits_hospital_total_limit",toJson x.fitsHospital),("fits_verified_total_supported_by_federal_funds",toJson x.fitsFederal),
    ("settlement_cent_numerator", if !cc && mode == "final" && fits then toJson x.settlementNumerator else Json.null),
    ("final_after_june_30_deadline", if !cc && mode == "final" then toJson (decide (assessment > 20110630)) else Json.null),
    ("actual_hospital_award_cents",Json.null)]

private def enactment (args : List String) : Except String Json := do
  let [y,m,d,cutoff,target] := args | throw "Supply legislative snapshot and separate service date."
  let when ← date (y++"-"++m++"-"++d)
  if when > (← date cutoff) then throw "The statutory snapshot is later than the knowledge cutoff."
  let some r := enactedTemporary ⟨when⟩ | throw "No traced temporary-pool enactment for this snapshot."
  let service ← date target
  return Json.mkObj [("status","enacted_temporary_pool"),("first_service",toJson 20100601),("last_service",toJson r.lastService),
    ("target_service_in_window",toJson (decide (20100601 ≤ service ∧ service ≤ r.lastService))),
    ("service_months",toJson r.serviceMonths),("printed_funding_reference_months",toJson r.fundingReferenceMonths),
    ("service_and_funding_wording_differ",toJson (r.serviceMonths != r.fundingReferenceMonths)),
    ("state_fy2010_appropriation_dollars",toJson r.stateFY2010),("state_fy2011_appropriation_dollars",toJson r.stateFY2011),
    ("total_state_appropriation_dollars",toJson (r.stateFY2010+r.stateFY2011)),("observed_expenditures_cents",Json.null)]

def runMinnesotaDSH (args : List String) : IO Unit := do
  let r := match args with
    | "mn-dsh-temporary-enacted-calendar" :: rest => enactment rest
    | "mn-dsh-minnesotacare-priority" :: rest => calculate "care" rest
    | "mn-dsh-coordinated-care-pool" :: rest => calculate "coordinated" rest
    | "mn-dsh-temporary-uncompensated-settlement" :: rest => calculate "temporary" rest
    | _ => .error "Unknown Minnesota historical DSH method."
  IO.println (match r with | .ok j => j | .error s => Json.mkObj [("status","unresolved"),("reason",toJson s)]).compress
