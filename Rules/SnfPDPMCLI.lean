import Rules.SnfPDPM
import Rules.SourceTime
import Lean.Data.Json
import Std.Time

open Rules.SnfPDPM Lean Std.Time

private def dayNumber (s : String) : IO Int := do
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Expected a civil date."
  match PlainDate.fromSQLDateString s with
  | .ok d => pure d.toDaysSinceUNIXEpoch.toInt
  | .error e => throw <| IO.userError e

private def natural (s : String) : IO Nat := do
  let some n := s.toNat? | throw <| IO.userError "Expected a nonnegative scaled integer."
  return n

private def unknown (reason : String) : IO Unit :=
  IO.println (Json.mkObj [("status", "unresolved"), ("reason", toJson reason)]).compress

def runSnfPDPM (args : List String) : IO Unit := do
  let ["medicare-snf-pdpm-fy2025", y, m, d, cutoff, fromDay, hipps, prior, units,
      location, quality, b20, wage, vbp, record, scope] := args |
    throw <| IO.userError "Expected one FY 2025 PDPM segment and its facility facts."
  if scope != "yes" || [fromDay, hipps, prior, units, wage, vbp, record].contains "unknown" then
    return ← unknown "Verify covered Part A SNF services, uninterrupted counting, HIPPS and the facility facts."
  let through ← dayNumber (String.intercalate "-" [y,m,d])
  let start ← dayNumber fromDay
  let availableCutoff ← dayNumber cutoff
  let [known, id] := record.splitOn "/" | return ← unknown "Supply YYYY-MM-DD/claim-record."
  let recorded ← dayNumber known
  if id.trim.isEmpty || id == "unknown" || recorded < through || availableCutoff < recorded then
    return ← unknown "The priced line and provider facts must be evidenced by the review cutoff."
  let count ← natural units
  if start < (← dayNumber "2024-10-01") || through ≥ (← dayNumber "2025-10-01") ||
      start > through || count > (through - start + 1).toNat then
    return ← unknown "Verify the FY 2025 line dates and covered service units."
  if !["urban","rural"].contains location || !["full","reduced"].contains quality ||
      !["present","absent"].contains b20 then
    return ← unknown "Verify facility location, QRP status and the claim diagnosis."
  let some rates := componentRates hipps (location == "rural") (quality == "reduced") (b20 == "present") |
    return ← unknown "Unsupported PDPM HIPPS code or group combination."
  match price rates (← natural prior) count (← natural wage) (← natural vbp) with
  | .error message => unknown message
  | .ok l =>
    IO.println (Json.mkObj [("status", "conditional_on_verified_claim"), ("hipps", toJson hipps),
      ("paid_nta_group", toJson (String.singleton rates.paidNta)), ("paid_days", toJson l.days),
      ("pt_rate_cents", toJson rates.ptCents), ("ot_rate_cents", toJson rates.otCents),
      ("slp_rate_cents", toJson rates.slpCents), ("nursing_rate_cents", toJson rates.nursingCents),
      ("nta_rate_cents", toJson rates.ntaCents), ("non_case_mix_rate_cents", toJson rates.nonCaseMixCents),
      ("pt_ot_units_100", toJson l.ptOtUnits100), ("nta_units_100", toJson l.ntaUnits100),
      ("pt_ot_cents", toJson l.therapyCents), ("nta_cents", toJson l.ancillaryCents),
      ("slp_nursing_non_case_mix_cents", toJson l.otherCents), ("pre_wage_cents", toJson l.preWageCents),
      ("wage_adjusted_cents", toJson l.wageAdjustedCents), ("prospective_cents", toJson l.prospectiveCents),
      ("vbp_difference_cents", toJson ((l.prospectiveCents : Int) - (l.wageAdjustedCents : Int)))]).compress
