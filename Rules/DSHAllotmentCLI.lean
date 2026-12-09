import Lean.Data.Json
import Rules.DSHAllotment

open Lean Rules.SourceTime Rules.DSHAllotment

private def day (s : String) := (parseDate s).elim (Except.error "Supply a valid civil date.") Except.ok
private def ymd (y m d : String) := day (y++"-"++m++"-"++d)
private def nat (s : String) := s.toNat?.elim (Except.error "Supply whole nonnegative cents.") Except.ok
private def recDate (record : String) : Except String Nat := do
  let [when,id] := record.splitOn "/" | throw "Supply a dated record with an identifier."
  if id.isEmpty then throw "Missing record identifier."
  day when
private def verifiedBool (s : String) : Except String Bool := match s with
  | "eligible" => pure true | "ineligible" => pure false | _ => throw "Verify the state's eligibility for this quarter."
private def status (s : String) := ("status",toJson s)
private def rowFields (r : Published) (fy : Nat) : List (String × Json) :=
  [("federal_fy",toJson fy),("state",toJson r.state),("low_dsh_state",toJson r.lowDSH),
   ("edition_status",toJson (if fy ≤ 2021 then "final" else "preliminary")),
   ("regular_fmap_basis_points",toJson r.regularFMAP),("unadjusted_federal_dollars",toJson r.ordinaryFederal),
   ("arp_adjusted_maximum_federal_dollars",toJson r.adjustedFederal),("total_computable_ceiling_dollars",toJson r.totalComputable),
   ("printed_federal_register_page",toJson r.printedPage),("hospital_payment_amount",Json.null)]

private def annual (ledger : Bool) (args : List String) : Except String Json := do
  let y::m::d::cutoff::state::tail := args | throw "Supply funding date, access cutoff, and state."
  let funding := EventDay.mk (← ymd y m d)
  let some row := statePublication funding state | throw "No verified state-year in this notice."
  let fields := rowFields row (federalYear funding)
  if !ledger then
    unless tail.isEmpty do throw "Unexpected payment facts."
    return Json.mkObj (status "published_state_ceiling"::fields)
  let [paid,eligibility,total,usedTotal,usedFederal,verified,record] := tail | throw "Supply a dated reconciled matched state ledger."
  unless verified == "verified" do throw "Verify covered ordinary DSH payments, all prior state charges and separate program limits."
  let result ← checkFunding funding ⟨← day paid⟩ ⟨← day cutoff⟩ (← recDate record) state
    (← verifiedBool eligibility) (← nat total) (← nat usedTotal) (← nat usedFederal)
  return Json.mkObj ([status "conditional_edition_funding_comparison",("payment_fmap_basis_points",toJson result.matchingBps),
    ("federal_charge_cent_numerator",toJson result.federalNumerator),("federal_charge_cent_denominator",toJson 10000),
    ("federal_room_before_cents",toJson result.federalRoom),("total_room_before_cents",toJson result.totalRoom),
    ("fits_federal_ceiling",toJson result.fitsFederal),("fits_total_ceiling",toJson result.fitsTotal)] ++ fields)

private def previous (args : List String) : Except String Json := do
  let [y,m,d,_,state] := args | throw "Supply the fiscal year date and state."
  let funding := EventDay.mk (← ymd y m d)
  let some amount := priorFederal funding state | throw "No verified preliminary state amount for these dates."
  let fy := federalYear funding
  return Json.mkObj [status "published_state_ceiling",("state",toJson state),("federal_fy",toJson fy),
    ("edition_status","preliminary"),("arp_adjusted_maximum_federal_dollars",toJson amount),
    ("printed_federal_register_pages",toJson (if fy == 2020 then "14871–14872" else "14874–14875")),
    ("hospital_payment_amount",Json.null)]

private def statutory (tn : Bool) (args : List String) : Except String Json := do
  let [y,m,d,cutoff,target] := args | throw "Supply the legal snapshot and funding date."
  let snap := EventDay.mk (← ymd y m d)
  if snap.value > (← day cutoff) then throw "The enacted-law snapshot must be observable by the cutoff."
  let funding := EventDay.mk (← day target)
  if tn then
    let some period := tennessee snap funding | throw "No verified Tennessee statutory amount for these dates."
    return Json.mkObj [status "statutory_tennessee_period_amount",("state","TN"),("period_start",toJson period.start),
      ("period_end",toJson period.endDay),("federal_period_dollars",toJson period.dollars),("hospital_payment_amount",Json.null)]
  let some result := reductionSchedule snap funding | throw "No reviewed schedule for this legal snapshot and funding year."
  return Json.mkObj [status "enacted_national_schedule",("federal_fy",toJson result.year),
    ("national_scheduled_reduction_dollars",toJson result.nationalDollars),("period_start",toJson result.start),
    ("period_end",toJson result.endDay),("funding_date_in_scheduled_period",toJson (result.start.any fun first => first ≤ funding.value)),
    ("actual_federal_draw_reduction",Json.null)]

private def quarter (args : List String) : Except String Json := do
  let [y,m,d,cutoff,state,base,cut,record] := args | throw "Supply a dated state allocation, original federal amount and assigned reduction."
  let funding := EventDay.mk (← ymd y m d)
  unless federalYear funding == 2028 && ((publishedRows 2020).any fun r => r.state == state) do
    throw "This computation covers the 50 states and DC for FY2028 under the February 2026 amendment."
  if (← recDate record) > (← day cutoff) then throw "The assigned state allocation must be accessible."
  let original ← nat base
  let some amount := assignedQuarter original (← nat cut) | throw "Assigned annual reduction exceeds the state or national limit."
  return Json.mkObj [status "conditional_verified_state_allocation",("state",toJson state),
    ("quarterly_draw_reduction_cent_numerator",toJson amount),("quarterly_draw_reduction_cent_denominator",toJson 4),
    ("remaining_annual_allotment_cents",toJson (original-amount)),("observed_disallowance",Json.null)]

def runDSHAllotment (args : List String) : IO Unit := do
  let result := match args with
    | "medicaid-dsh-earlier-preliminary-allotment" :: rest => previous rest
    | "medicaid-dsh-federal-published-allotment" :: rest => annual false rest
    | "medicaid-dsh-quarterly-match-and-allotment" :: rest => annual true rest
    | "medicaid-dsh-national-reduction-schedule" :: rest => statutory false rest
    | "medicaid-dsh-tennessee-statutory-allotment" :: rest => statutory true rest
    | "medicaid-dsh-assigned-quarterly-reduction" :: rest => quarter rest
    | _ => .error "Unknown Medicaid DSH allotment method."
  IO.println (match result with | .ok j => j | .error msg => Json.mkObj [status "unresolved",("reason",toJson msg)]).compress
