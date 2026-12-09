import Rules.HomeHealthTiming
import Lean.Data.Json

open Rules.HomeHealthTiming

private def civil (s : String) : Option Nat := Rules.SourceTime.parseDate s >>= day

private def snapshot (s : String) : Option Coverage := do
  let [a,b,p,k,id] := s.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown")
  return ⟨← civil a,← civil b,← civil p,← civil k⟩

private def row (s : String) : Option HistoryRow := do
  let [id,kind,a,b,p,k,state] := s.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown" && (state == "active" || state == "cancelled"))
  return ⟨id,kind,← civil a,← civil b,← civil p,← civil k,state == "cancelled"⟩

private def rows (s : String) : Option (List HistoryRow) :=
  if s == "none" then some [] else (s.splitOn ",").mapM row

private def discharge (s : String) : Option Discharge := do
  let [d,c] := s.splitOn "/" | none
  return (← civil d,c)

private def packed (y m d : String) : Option Nat := do
  day ((← y.toNat?)*10000 + (← m.toNat?)*100 + (← d.toNat?))

def runHomeHealthTiming (args : List String) : IO Unit := do
  let [_,sy,sm,sd,ey,em,ed,py,pm,pd,cutoff,admission,claim,hh,stay,prior,stays,occ] := args
    | throw <| IO.userError "Expected home health service, processing and source-history dates."
  let output : Option Result := do
    guard (sy == "2025" && ey == "2025")
    let [date,id] := claim.splitOn "/" | none
    guard (!id.trim.isEmpty && id != "unknown")
    let reported ← if occ == "none" then some [] else (occ.splitOn ",").mapM discharge
    resolve (← packed sy sm sd) (← packed ey em ed) (← packed py pm pd) (← civil cutoff)
      (← civil admission) (← civil date) (snapshot hh) (snapshot stay) (rows prior) (rows stays) reported
  let j := match output with
    | none => Lean.Json.mkObj [("status","unresolved")]
    | some r =>
      let both := r.finalTiming.isSome && r.referral.isSome
      Lean.Json.mkObj [("status",if both then "classified" else "history_unresolved"),
        ("initial_claim_in_admission",Lean.toJson r.initialClaim),("provisional_timing",.str r.provisionalTiming),
        ("timing",Lean.toJson r.finalTiming),("referral",Lean.toJson r.referral),("referral_basis",.str r.referralBasis)]
  IO.println j.compress
