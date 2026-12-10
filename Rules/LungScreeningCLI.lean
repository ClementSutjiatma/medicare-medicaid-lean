import Rules.LungScreening
import Lean.Data.Json

open Lean Rules.LungScreening Rules.SourceTime

private def flag : String → Except String (Option Bool)
  | "yes" => pure (some true) | "no" => pure (some false) | "unknown" => pure none
  | _ => throw "Use yes, no or unknown for each documented condition."

private def count (s : String) : Except String (Option Nat) := do
  if s == "unknown" then return none
  let some n := s.toNat? | throw "Use a nonnegative whole number or unknown."
  return some n

private def day (s : String) : Except String EventDay := do
  let some n := parseDate s | throw "Expected a valid YYYY-MM-DD date."
  return ⟨n⟩

private def missing (reason : String) : Json :=
  Json.mkObj [("status", "unresolved"), ("reason", reason)]

private def visibleRecord (s : String) (service cutoff : Nat) : Except String (Option Nat) := do
  if s == "unknown" then return none
  let [date, id] := s.splitOn "/" | throw "Use YYYY-MM-DD/record-id or unknown."
  let d ← day date
  return if !id.trim.isEmpty && id != "unknown" && service ≤ d.value && d.value ≤ cutoff then some d.value else none

private def screening (args : List String) : Except String Json := do
  let method :: y :: m :: d :: asOf :: record :: rest := args | throw "Expected a dated screening review."
  let service ← day (String.intercalate "-" [y,m,d])
  let cutoff ← day asOf
  let some observed ← visibleRecord record service.value cutoff.value
    | return missing "A completed service record available by this cutoff is required."
  if method == "medicare-ldct-transition-review" then
    let [referred] := rest | throw "Supply the referral record for the LDCT transition."
    if !inTransition service then return missing "Service outside the CR 12691 adjustment interval."
    let referral ← match referred with
      | "unknown" => pure "unknown"
      | "none" => pure "no referral documented through the record date"
      | date => do
        let referralDay ← day date
        pure (if referralDay.value < service.value || observed < referralDay.value
          then "date inconsistent with the service or the record" else "brought to contractor attention")
    if referral == "date inconsistent with the service or the record" then return missing referral
    return Json.mkObj [("status", "published_adjustment_instructions"), ("referral", toJson referral),
      ("contractor_search", "shall not search"), ("contractor_action_if_referred", "may adjust"),
      ("provider_guidance_if_referred", "will adjust"), ("actual_adjustment", Json.null)]
  let some edition := editionOn service | return missing "Outside the reviewed NCD editions."
  let program :: age :: packs :: symptoms :: smoking :: order :: visit :: sdm :: aid :: adherence :: tobacco :: board :: reporting ::
       written :: practitioner :: counsel :: radiology :: cts :: education :: dose :: cessation :: registry :: prior :: priceInputs := rest
    | throw "Expected all LDCT scan facts."
  if (← flag program) != some true then return missing "Confirm Original Medicare Part B for the screening service."
  let phase ← match visit with
    | "first" => pure Visit.first | "repeat-counseled" => pure Visit.repeatWithCounseling
    | "repeat" => pure Visit.repeatWithoutCounseling | "unknown" => pure Visit.unknown
    | _ => throw "Use first, repeat-counseled, repeat or unknown."
  let smokingHistory ← match smoking with
    | "current" | "quit-within-15-years" => pure (some true)
    | "never" | "quit-over-15-years" => pure (some false)
    | "unknown" => pure none | _ => throw "Unrecognized smoking history."
  let history ← match prior with
    | "none" => pure History.noPriorPaid | "unknown" => pure History.unknown
    | date => pure (History.paid (← day date))
  if let .paid previous := history then
    if previous.value > service.value || phase == .first then return missing "Inconsistent screening history."
  let f : Scan := ⟨← count age, ← count packs, ← flag symptoms, smokingHistory, ← flag order,
    phase, ← flag sdm, ← flag aid, ← flag adherence, ← flag tobacco, ← flag board, ← flag reporting,
    ← flag written, ← flag practitioner, ← flag counsel, ← flag radiology, ← count cts, ← flag education,
    ← flag dose, ← flag cessation, ← flag registry, history⟩
  let criteria := evaluate edition f
  let interval := frequency service history
  let status := if !criteria.failed.isEmpty then "outside_ncd_screening_criteria"
    else if !criteria.missing.isEmpty || interval.isNone then "unresolved"
    else if interval == some false then "frequency_edit_requires_mac_review"
    else "covered_screening_on_supplied_facts"
  let share := if status == "covered_screening_on_supplied_facts" then toJson (0 : Nat) else Json.null
  let result := Json.mkObj [("status", toJson status), ("ncd_version", toJson (if edition == .original then 1 else 2)),
    ("failed_criteria", toJson criteria.failed), ("missing_criteria", toJson criteria.missing),
    ("annual_frequency_met", toJson interval), ("part_b_deductible_cents", share), ("coinsurance_cents", share)]
  if method != "medicare-ldct-global-price-2025-jan" then
    if !priceInputs.isEmpty then throw "Unexpected price inputs."
    return result
  let [carrier, locality, charge, assignedGlobal] := priceInputs | throw "Supply carrier, locality, charge cents and global billing evidence."
  let mut payment := Json.null
  let mut reason := "Screening criteria or frequency require review."
  if status == "covered_screening_on_supplied_facts" then
    reason := "A verified assigned office global service, positive charge and applicable January 2025 rate are required."
    let ordinary ← flag assignedGlobal
    let billed ← count charge
    if ordinary == some true && 20250101 ≤ service.value && service.value < 20250201 then
      if let (some amount, some (fee, row)) := (billed, officePrice202501 carrier locality) then
        if amount > 0 then
          payment := Json.mkObj [("participating_fee_cents", toJson fee), ("gross_medicare_cents", toJson (min amount fee)),
            ("pf_all_row", toJson row), ("patient_cost_sharing_cents", toJson (0 : Nat))]
  return result.mergeObj (Json.mkObj [("payment", payment),
    ("payment_review_reason", if payment == Json.null then toJson reason else Json.null)])

def runLungScreening (args : List String) : IO Unit := do
  match screening args with
  | .ok result => IO.println result.compress
  | .error msg => throw <| IO.userError msg
