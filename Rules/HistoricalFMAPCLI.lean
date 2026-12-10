import Rules.HistoricalFMAP
import Lean.Data.Json

namespace Rules.HistoricalFMAPCLI
open Lean Rules.HistoricalFMAP Rules.SourceTime

private def day (s : String) : Except String Nat :=
  (parseDate s).elim (.error "Invalid calendar date.") pure

private def runReview (args : List String) : Except String Json := do
  let method :: y :: m :: d :: cutoff :: state :: rest := args | throw "Missing expenditure date or jurisdiction."
  let date ← day (String.intercalate "-" [y,m,d])
  let knowledge ← day cutoff
  let some year := fiscalYear ⟨date⟩ | throw "No annual rate assigned to the July–September 1976 transition quarter."
  if method == "medicaid-historical-fmap-aspe" then
    if !rest.isEmpty then throw "Unexpected table arguments."
    let some rate := tableRate year state | throw "No historical base cell for this jurisdiction and fiscal year."
    let row ← (historicalRows.find? fun r => r.1 == state).elim (.error "Unknown state.") pure
    return Json.mkObj [("status","published_series"),("fiscal_year",toJson year),("state",toJson state),
      ("aspe_base_rate_bp",toJson rate),("aspe_printed_hold_harmless_bp",toJson (if year == 1987 then row.2.2 else none)),
      ("verified_federal_payment_cents",Json.null)]
  if method != "medicaid-fmap-fy1987-hold-harmless" || year != 1987 then throw "Outside the reviewed FY1987 §1903 calculation."
  let [scope, evidenceMode, observed, base] := rest | throw "Supply expenditure class, evidence status, record date and eligible cents."
  if scope != "same-base-ordinary-section-1903" then throw "Other programs, special rates and changes to the claim base need separate review."
  if evidenceMode != "stipulated" && evidenceMode != "documented" then throw "Specify stipulated or documented evidence."
  let record ← day observed
  if record > knowledge || (evidenceMode == "documented" && record < date) then throw "Expenditure evidence unavailable on the supplied dates."
  let some cents := base.toNat? | throw "Supply a nonnegative reconciled regular expenditure in whole cents."
  let some (printed,annual) := registerPair state | throw "Jurisdiction absent from these tables."
  let old := correctedBiennial state printed
  let rate := protectedRate old annual
  return Json.mkObj [("status","conditional_section_1903_match"),("fiscal_year",toJson year),("state",toJson state),
    ("facts",toJson evidenceMode),("record_available_by",toJson observed),("original_biennial_bp",toJson printed),("corrected_biennial_bp",toJson old),("recalculated_bp",toJson annual),
    ("protected_bp",toJson rate),("protection_increases_match_on_this_base",toJson (decide (old*cents > annual*cents))),
    ("eligible_base_cents",toJson cents),("federal_share_cent_numerator",toJson (cents*rate)),
    ("increase_over_recalculated_cent_numerator",toJson (cents*(rate-annual))),("denominator",toJson 10000),
    ("actual_federal_draw_cents",Json.null)]

def run (args : List String) : IO Unit :=
  IO.println (match runReview args with | .ok j => j | .error msg => Json.mkObj [("status","unresolved"),("reason",toJson msg)]).compress

end Rules.HistoricalFMAPCLI
