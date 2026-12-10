import Rules.SourceTime

namespace Rules.HomeHealthTiming

/-- Packed civil date to day number for differences across years, including leap days. -/
def day (packed : Nat) : Option Nat := do
  let y := packed / 10000
  let m := packed / 100 % 100
  let d := packed % 100
  guard (y > 0 && Rules.Enrollment.validDate y m d)
  let previous := y-1
  let monthStart ← [0,31,59,90,120,151,181,212,243,273,304,334][m-1]?
  let leap := y%4 == 0 && (y%100 != 0 || y%400 == 0)
  return previous * 365 + previous/4 - previous/100 + previous/400 + monthStart + d +
    (if m > 2 && leap then 1 else 0)

structure Coverage where
  start : Nat
  finish : Nat
  processing : Nat
  known : Nat
  deriving Repr, DecidableEq

/-- A complete reconciled extract, restricted to the named historical processing event. -/
def covers (snap : Coverage) (first last processing cutoff : Nat) : Bool :=
  snap.start ≤ first && last ≤ snap.finish && snap.processing == processing &&
    processing ≤ snap.known && snap.known ≤ cutoff

structure HistoryRow where
  id : String
  kind : String
  start : Nat
  finish : Nat
  posted : Nat
  known : Nat
  cancelled : Bool
  deriving Repr, DecidableEq

/-- The latest unambiguously ordered revision available for this claim at both cutoffs. -/
def revisions (rows : List HistoryRow) (processing cutoff : Nat) : Option (List HistoryRow) := do
  let visible := rows.filter (fun r => r.posted ≤ processing && r.known ≤ cutoff)
  guard (visible.all (fun r => r.finish ≤ r.posted && r.posted ≤ r.known && !r.id.isEmpty))
  let ids := (visible.map HistoryRow.id).eraseDups
  let chosen ← ids.mapM fun id => do
    let matching := visible.filter (·.id == id)
    let newest ← (matching.map HistoryRow.posted).max?
    let [row] := (matching.filter (·.posted == newest)).eraseDups | none
    return row
  return chosen.filter (!·.cancelled)

def timing (current : Nat) (rows : List HistoryRow) : Option String := do
  let eligible := rows.filter (fun r => r.start < current &&
    ["ffs-full","msp-full","ffs-partial","msp-partial"].contains r.kind)
  guard (rows.all (fun r => ["ffs-full","msp-full","ffs-partial","msp-partial","ma","other"].contains r.kind))
  let anchors ← eligible.mapM fun r => do
    let anchor := if ["ffs-full","msp-full"].contains r.kind then r.start+29 else r.finish
    guard (r.start ≤ r.finish && r.finish ≤ r.start+29 && anchor < current)
    return anchor
  return if anchors.any (fun anchor => current ≤ anchor + 60) then "late" else "early"

abbrev Discharge := Nat × String

def reported (current : Nat) (initial : Bool) (reportedCodes : List Discharge) :
    Option (Option Discharge) := do
  match reportedCodes with
  | [] => return none
  | [(d,code)] =>
    guard (d ≤ current && current ≤ d+14 && (code == "61" || (initial && code == "62")))
    return some (d,code)
  | _ => none

def source (current : Nat) (initial : Bool) (rows : List HistoryRow) (occ : Option Discharge) :
    Option String := do
  guard (rows.all fun r => ["acute","snf","swing","irf","ltch","ipf","observation","er","other"].contains r.kind &&
    r.start ≤ r.finish)
  let discharges := rows.filterMap fun r =>
    if r.finish ≤ current && current ≤ r.finish+14 then
      if r.kind == "acute" then some (r.finish,"61")
      else if initial && ["snf","swing","irf","ltch","ipf"].contains r.kind then some (r.finish,"62")
      else none
    else none
  let candidates := occ.toList ++ discharges
  if candidates.isEmpty then return "community"
  let lastDay ← (candidates.map Prod.fst).max?
  let [code] := ((candidates.filter (·.1 == lastDay)).map Prod.snd).eraseDups | none
  return code

structure Result where
  initialClaim : Bool
  provisionalTiming : String
  finalTiming : Option String
  referral : Option String
  referralBasis : String
  deriving Repr, DecidableEq

def resolve (start endDay processing cutoff admission claimKnown : Nat)
    (hhSnap staySnap : Option Coverage) (prior stays : Option (List HistoryRow))
    (occurrences : List Discharge) : Option Result := do
  guard (admission ≤ start && start ≤ endDay && endDay < start + 30 && endDay ≤ processing &&
    processing ≤ cutoff && endDay ≤ claimKnown && claimKnown ≤ cutoff)
  let initial := start == admission
  let finalTiming := do
    let snapshot ← hhSnap
    guard (covers snapshot (start - 89) start processing cutoff)
    timing start (← revisions (← prior) processing cutoff)
  let validReport := reported start initial occurrences
  let complete := (staySnap.map fun snap => covers snap (start - 14) start processing cutoff).getD false
  let referral := do
    let occ ← validReport
    if complete then return ← source start initial (← revisions (← stays) processing cutoff) occ
    return (← occ).2
  let basis := if referral.isNone then "unresolved" else if complete then "claim_and_history" else "claim"
  return ⟨initial,if initial then "early" else "late",finalTiming,referral,basis⟩

theorem sixty_day_neighbor :
    timing 100 [⟨"a","ffs-full",11,39,40,40,false⟩] = some "late" ∧
    timing 101 [⟨"a","ffs-full",11,39,40,40,false⟩] = some "early" := by decide

theorem same_day_and_day_fourteen :
    reported 100 true [(86,"62")] = some (some (86,"62")) ∧
    reported 100 true [(100,"61")] = some (some (100,"61")) ∧
    reported 100 false [(86,"62")] = none := by decide

theorem later_cancel_changes_view :
    let first : HistoryRow := ⟨"a","ffs-full",1,30,30,30,false⟩
    let cancel := {first with posted := 60, known := 62, cancelled := true}
    revisions [first,cancel] 59 70 = some [first] ∧ revisions [first,cancel] 60 62 = some [] := by decide

end Rules.HomeHealthTiming
