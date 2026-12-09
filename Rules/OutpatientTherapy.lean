import Rules.SourceTime
import Lean.Data.Json

namespace Rules.OutpatientTherapy

def kxThreshold : Nat := 241000
def reviewThreshold : Nat := 300000

def bucket (discipline : String) := if discipline == "GO" then "OT" else "PT_SLP"
def crosses (prior current threshold : Nat) : Bool := decide (prior + current > threshold)

structure Line where
  id : String
  code : String
  discipline : String
  units : Nat
  full : Nat
  reduced : Nat
  pe : Nat
  charge : Nat
  kx : Bool
  assistant : String
  necessity : String
  notice : String
  deriving Repr

def paired (l : Line) :=
  l.assistant == "none" || (l.assistant == "CQ" && l.discipline == "GP") ||
    (l.assistant == "CO" && l.discipline == "GO")

/-- Rows in the published CY2025 MPPR table intersected with active always-therapy codes. -/
private def therapyCodes : List String :=
  ["92507","92508","92521","92522","92523","92524","92526","92597",
   "92607","92609","96125","97012","97016","97018","97022","97024",
   "97026","97028","97032","97033","97034","97035","97036","97110",
   "97112","97113","97116","97124","97140","97150","97161","97162",
   "97163","97164","97165","97166","97167","97168","97530","97533",
   "97535","97537","97542","97750","97755","97760","97761","97763",
   "G0281","G0283","G0329"]

private def lineOK (l : Line) :=
  !l.id.isEmpty && therapyCodes.contains l.code && ["GP","GN","GO"].contains l.discipline && l.units > 0 && l.full > 0 &&
  l.reduced > 0 && l.reduced ≤ l.full && l.pe > 0 && paired l &&
  ["covered","unnecessary","never-covered","NCD270.6"].contains l.necessity &&
  ["none","valid-GA-option1","GZ","other"].contains l.notice

private def anyAmount (l : Line) (top : String) :=
  l.reduced * l.units + if l.id == top then l.full-l.reduced else 0

/-- When several distinct lines tie on PE RVU and full fee, only an evidenced
contractor allocation may break the tie. Units of the same line share one full fee. -/
def highest (ls : List Line) (observed : String) : Option String := do
  if ls.isEmpty then return "none"
  let pe := (ls.map Line.pe).foldl max 0
  let candidates := ls.filter (fun l => l.pe == pe)
  let full := (candidates.map Line.full).foldl max 0
  let top := (candidates.filter (fun l => l.full == full)).map Line.id
  match top with
  | [id] =>
    guard (observed == "unknown" || observed == id)
    return id
  | _ =>
    guard (top.contains observed)
    return observed

structure Opening where
  pt : Nat
  ot : Nat
  deductible : Nat
  deriving Repr

private def balance (o : Opening) (l : Line) := if l.discipline == "GO" then o.ot else o.pt

private def allowance (l : Line) (winner : String) := min (anyAmount l winner) l.charge

private def bucketTotal (ls : List Line) (disc winner : String) :=
  ((ls.filter (fun l => l.necessity == "covered" && bucket l.discipline == bucket disc)).map (allowance · winner)).sum

private def anticipatedCharge (l : Line) := l.units == 1 || l.charge ≥ l.full*l.units

private def denied (l : Line) : Lean.Json :=
  let disposition := if l.necessity == "never-covered" then "statutory_exclusion_patient_liability_review"
    else if l.notice == "valid-GA-option1" then "valid_ABN_option1_claim_denial_review"
    else "medical_necessity_denial_provider_liability"
  Lean.Json.mkObj [("line",.str l.id),("status",.str disposition),("covered_allowed_cents",0),("coverage_basis",if l.necessity == "NCD270.6" then .str "NCD_270.6" else .null),
    ("beneficiary_billable_cents",.null)]

private def money (l : Line) (allowed applied : Nat) (qmb : String) : Lean.Json :=
  let remainder := allowed-applied
  -- Numerator over 500 cents. CQ/CO reduces only the Medicare amount after deductible
  -- and MPPR. The reduction does not change the annual expense or calculated coinsurance.
  let primary := remainder * 4 * (if l.assistant == "none" then 100 else 85)
  Lean.Json.mkObj [("deductible_cents",Lean.toJson applied),
    ("coinsurance_fifths_of_cent",Lean.toJson remainder),
    ("medicare_pre_sequestration_500ths_of_cent",Lean.toJson primary),
    ("beneficiary_billable_cents",if qmb == "qmb" then 0 else .null)]

def calculate (setting evidence qmb observed : String) (o : Opening) (ls : List Line) : Lean.Json := Id.run do
  let stop := fun (s : String) => Lean.Json.mkObj [("status",.str s),("lines",.null)]
  if evidence != "verified-complete" || ls.isEmpty || !ls.all lineOK ||
      (ls.map Line.id).eraseDups.length != ls.length then return stop "claim_or_modifier_unresolved"
  if ls.any (fun l => (l.code == "97026") != (l.necessity == "NCD270.6")) then
    return stop "restricted_indication_review"
  if !["private-therapy-837p","institutional-mpfs-837i"].contains setting then return stop "setting_or_payer_route_unresolved"
  if !(ls.all fun l => if l.necessity == "covered" then l.notice == "none" else !l.kx && l.notice != "other") then
    return stop "necessity_attestation_or_ABN_conflict"
  let covered := ls.filter (·.necessity == "covered")
  let some winner := highest covered observed | return stop "MPPR_tie_allocation_unresolved"
  if !covered.all anticipatedCharge then return stop "multiunit_low_charge_allocation_unresolved"
  let mut account := o
  let mut outputs := #[]
  let mut held := false
  for l in ls do
    if l.necessity != "covered" then
      outputs := outputs.push (denied l)
      continue
    let allowed := allowance l winner
    let prior := balance account l
    let institution := setting == "institutional-mpfs-837i"
    let groupWillCross := crosses (balance o l) (bucketTotal covered l.discipline winner) kxThreshold
    let needs := if institution then groupWillCross else crosses prior allowed kxThreshold
    let review := crosses prior allowed reviewThreshold
    let basis := [("line",Lean.Json.str l.id),("HCPCS",.str l.code),("threshold_group",.str (bucket l.discipline)),
      ("required_KX",Lean.toJson needs),("MPPR_fee_cents",Lean.toJson (anyAmount l winner)),
      ("candidate_allowed_cents",Lean.toJson allowed),("targeted_review_threshold_exceeded",Lean.toJson review)]
    if needs && !l.kx then
      outputs := outputs.push (Lean.Json.mkObj (basis ++ [("status",.str "required_KX_missing"),
        ("covered_allowed_cents",.null),("beneficiary_billable_cents",.null)]))
      -- An actual MAC split, denial or reprocessing can change the ensuing claim
      -- balances. Do not roll unverified amounts forward.
      held := true
      break
    let applied := min account.deductible allowed
    outputs := outputs.push (Lean.Json.mkObj (basis ++ [("status",.str "conditional_on_verified_claim"),
      ("covered_allowed_cents",Lean.toJson allowed),("shares",money l allowed applied qmb)]))
    account := if l.discipline == "GO" then {account with ot := account.ot+allowed, deductible := account.deductible-applied}
      else {account with pt := account.pt+allowed, deductible := account.deductible-applied}
  return Lean.Json.mkObj [("status",.str (if held then "missing_KX_adjudication_required" else "reviewed_claim")),
    ("full_rate_line",.str winner),("lines",.arr outputs),("ending_PT_SLP_cents",if held then .null else Lean.toJson account.pt),
    ("ending_OT_cents",if held then .null else Lean.toJson account.ot)]

def recovery (service denialDate processing cutoff : Nat) (record : Option Nat) (reason modifier claimType ability brought : String) : String := Id.run do
  if service/10000 != 2018 || denialDate < service || processing < denialDate || processing < 20180402 || processing > cutoff ||
      !((record.map fun x => decide (denialDate ≤ x ∧ x ≤ cutoff)).getD false) then return "record_or_processing_date_unresolved"
  if modifier != "KX" || !["professional","institutional-042x","institutional-043x","institutional-044x"].contains claimType ||
      !["before_legislative_indicators","invalid_Feb12_SPITAB_date"].contains reason then return "covered_denial_not_established"
  if reason == "invalid_Feb12_SPITAB_date" && (claimType != "professional" || denialDate < 20180212) then return "part_B_MAC_instruction_or_denial_date_unverified"
  if ability == "automatic" then return "automatic_reprocessing_directed"
  if ability == "cannot-auto" && brought == "yes" then return "reprocess_when_brought_to_attention"
  if ability == "cannot-auto" && brought == "no" then return "requires_referral_to_MAC"
  return "reprocessing_route_unresolved"

theorem threshold_equality : crosses 240000 1000 kxThreshold = false ∧ crosses 240000 1001 kxThreshold = true := by decide
theorem pt_speech_share_balance : bucket "GN" = bucket "GP" ∧ bucket "GO" ≠ bucket "GP" := by decide
theorem medical_review_boundary : crosses 299999 1 reviewThreshold = false ∧ crosses 299999 2 reviewThreshold = true := by decide

end Rules.OutpatientTherapy
