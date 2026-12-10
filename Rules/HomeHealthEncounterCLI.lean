import Rules.HomeHealthEncounter
import Lean.Data.Json

open Rules.HomeHealthEncounter

private def civil (s : String) : Option Nat := Rules.SourceTime.parseDate s >>= Rules.HomeHealthTiming.day

private def maybeDay (s : String) : Option (Option Nat) :=
  if s == "unknown" then some none else (civil s).map some

private def codedDate (s : String) : Option DocumentedDate :=
  if s == "unknown" then some .unknown else if s == "missing-in-reviewed-packet" then some .missing
  else (civil s).map .present

private def yn : String → Option Finding
  | "yes" => some .supported | "no" => some .unmet | "unknown" => some .unassessed | _ => none

private def provider : String → Option Performer
  | "physician" => some .physician | "np" => some .np | "cns" => some .cns | "pa" => some .pa
  | "cnm" => some .midwife | "other" => some .other | "unknown" => some .unknown | _ => none

private def role : String → Option Relationship
  | "certifier" => some .certifier | "privileged-direct" => some .privilegedDirect
  | "different-outpatient" => some .differentOutpatient | "unknown" => some .unknown | _ => none

private def label : Finding → String
  | .supported => "supported" | .unmet => "unmet" | .unassessed => "unassessed"

private def readFacts (args : List String) : Option Facts := do
  let [enc,signedDate,documented,p,r] := args.take 5 | none
  let [state,practice,related,signer,prompt] := args.drop 5 | none
  let encounter ← maybeDay enc
  let signedDay ← maybeDay signedDate
  let doc ← codedDate documented
  let performer ← provider p
  let relationship ← role r
  let stateCondition ← yn state
  let practiceCondition ← yn practice
  let relation ← yn related
  let signature ← yn signer
  let promptPlan ← yn prompt
  return ⟨encounter,signedDay,doc,performer,relationship,stateCondition,practiceCondition,relation,signature,promptPlan⟩

private def review (args : List String) : Option Result := do
  let [method,year,month,day,limit,scope,record] := args.take 7 | none
  let y ← year.toNat?
  let m ← month.toNat?
  let d ← day.toNat?
  guard (((y == 2025 && method == "medicare-home-health-initial-encounter-2025") ||
    (y == 2026 && method == "medicare-home-health-initial-encounter-2026")) && scope == "living-initial-ffs-in-person")
  let start ← Rules.HomeHealthTiming.day (y*10000 + m*100 + d)
  let [asRecorded,asKnown,id] := record.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown")
  let made ← civil asRecorded
  let known ← civil asKnown
  let cutoff ← civil limit
  let transition ← civil "2026-01-01"
  let f ← readFacts (args.drop 7)
  evaluate transition start made known cutoff f

def runHomeHealthEncounter (args : List String) : IO Unit := do
  let result := review args
  let j := match result with
    | none => Lean.Json.mkObj [("status","unassessed")]
    | some x => Lean.Json.mkObj [("status",.str (label x.combined)),("encounter_window",.str (label x.window)),
        ("performer",.str (label x.professional)),("encounter_date_documentation",.str (label x.dateDocumentation)),
        ("primary_reason",.str (label x.related)),("plan_author_signature",.str (label x.signature)),
        ("certification_timing",.str (label x.certificationTiming))]
  IO.println j.compress
