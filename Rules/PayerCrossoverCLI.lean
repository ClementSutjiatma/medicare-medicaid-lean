import Rules.PayerCrossover
import Lean.Data.Json

open Rules.PayerCrossover Lean
private def number (s : String) : Except String Nat := s.toNat?.elim (.error "Expected nonnegative cents or an integer.") .ok
private def optionalAmount (s : String) : Except String (Option Nat) := if s == "unknown" then pure none else some <$> number s
private def date (s : String) : Except String Nat := (Rules.SourceTime.parseDate s).elim (.error "Expected ISO civil date.") .ok
private def seen (s : String) : Except String Rules.SourceTime.AccessDay := do
  let [d,id] := s.splitOn "/" | throw "Supply date/record-identifier."
  if id.isEmpty then throw "Supply the underlying record identifier."
  return ⟨← date d⟩

private def method : String → Except String (Method × String)
  | "az-qmb-state-ffs" => pure (.arizonaFFS,"az")
  | "az-qmb-contractor" => pure (.arizonaContract,"az")
  | "ne-qmb-june-2017" => pure (.nebraskaPre,"ne")
  | "ne-qmb-july-2017" => pure (.nebraska2017,"ne")
  | "co-qmb-crossover-exceptions" => pure (.colorado,"co")
  | "co-nf-february-2000-adjustment" => pure (.coloradoRepair,"co")
  | "ri-qmb-inpatient-cost-ratio" => pure (.rhodeIsland,"ri")
  | "vt-qmb-inpatient-crossover" => pure (.vermont,"vt")
  | _ => throw "Unknown Medicare crossover method."

private def basis : String → Except String Basis
  | "comparable" => pure .comparable
  | "medicare-only" => pure .medicareOnly
  | "verified-incompatible-allowance" => pure .noMatchingRate
  | "original-crossover-lacks-detail-coding" => pure .transmissionMissingCodes
  | "ub04-nursing-facility-part-b" => pure .nfB
  | "ub04-dialysis-part-b" => pure .dialysis
  | "ub04-independent-rehab-part-b" => pure .independentRehab
  | "ub04-freestanding-rhc-part-b" => pure .freeRHC
  | "ub04-freestanding-fqhc-part-b" => pure .freeFQHC
  | "nf-accommodation" => pure .accommodation
  | "covered-part-a-snf-day" => pure .snfDay
  | "contract-payment-includes-sharing" => pure .prepaid
  | "inpatient-cost-report-ratio" => pure .inpatientRCC
  | "inpatient-crossover" => pure .inpatient
  | "part-b-ancillary-after-a-exhaustion" => pure .exhaustedAncillaryB
  | _ => throw "Unverified or unreviewed payment class."

private def run (args : List String) : Except String Ledger := do
  let [id,y,m,d,py,pm,pd,access,program,start,finish,elig,claim,source,verified,kind,allowed,paid,ded,coins,
      other,fee,rcc,benefitDay,approval,writeoff,observed] := args | throw "Supply dated service, processing, review and all claim fields."
  let (route,juris) ← method id
  let ratio ← if rcc == "unknown" then pure none else do
    let [num,den] := rcc.splitOn "/" | throw "Use the exact state-assigned ratio numerator/denominator."
    pure (some (← number num, ← number den))
  let plus := program == juris ++ "-qmb-plus"
  let c : Facts := ⟨plus, plus || program == juris ++ "-qmb-only", ⟨← date start⟩, ⟨← date finish⟩,
    ← seen elig, ← seen claim, ← seen source, verified == "yes", ← basis kind, ← number allowed,
    ← number paid, ← number ded, ← number coins, ← number other, ← optionalAmount fee, ratio, ← optionalAmount benefitDay,
    approval == "approved-with-support", ← number writeoff, ← optionalAmount observed⟩
  settle route ⟨← date (y ++ "-" ++ m ++ "-" ++ d)⟩ ⟨← date (py ++ "-" ++ pm ++ "-" ++ pd)⟩ ⟨← date access⟩ c

private def auditPacket (args : List String) : Except String Json := do
  let [_,y,m,d,yy,mm,dd,cutoff,k] := args | throw "Expected the published audit period, access day and row letter."
  if (← date (y ++ "-" ++ m ++ "-" ++ d)) != 20101001 || (← date (yy ++ "-" ++ mm ++ "-" ++ dd)) != 20120930 ||
      (← date cutoff) < 20261209 then throw "Require the actual audit period and verified source access."
  let key ← match k with
    | "A" => pure AuditRow.a
    | "B" => pure AuditRow.b
    | "C" => pure AuditRow.c
    | _ => throw "Select a published sample row A, B or C."
  let c := sampledClaim key
  let (due, difference) := auditReprice key
  return Json.mkObj [("status","published_oig_sample_replay"),("row",k),("sample_service_date",Json.null),
    ("sample_qmb_status",Json.null),("reported_medicare_cents",toJson c.medicare),("reported_sharing_cents",toJson c.sharing),
    ("reported_state_rate_cents",toJson c.stateRate),("reported_medicaid_paid_cents",toJson c.paid),
    ("oig_allowable_cents",toJson due),("oig_unallowable_cents",toJson difference)]

def runPayerCrossover (args : List String) : IO Unit := do
  if args.head? == some "co-oig-part-b-2011-2012" then
    let result := match auditPacket args with
      | .error why => Json.mkObj [("status","unresolved"),("reason",why)]
      | .ok item => item
    IO.println result.compress
    return
  let j := match run args with
    | .error reason => Json.mkObj [("status","unresolved"),("reason",toJson reason)]
    | .ok l => Json.mkObj [("status","conditional_on_verified_claim"),("medicaid_cents",toJson l.medicaid),
        ("beneficiary_medicare_cost_sharing_cents",toJson l.beneficiaryMedicareSharing),("observed_excess_cents",toJson l.observedExcess),
        ("observed_shortfall_cents",toJson l.observedShortfall),("ub04_field_54a_part_b_credit_cents",toJson l.priorPaymentsField54a)]
  IO.println j.compress
