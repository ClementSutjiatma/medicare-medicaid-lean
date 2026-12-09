import Rules.HomeHealthGroup
import Lean.Data.Json

open Rules.HomeHealthGroup

private def diagnosis (s : String) : Option Dx := do
  let [clinical, subchapter, co, low, promote, valid] := s.splitOn "/" | none
  guard (![clinical,subchapter,co].any String.isEmpty && [low,promote,valid].all (fun b => b == "0" || b == "1"))
  return ⟨clinical,subchapter,co,low == "1",promote == "1",valid == "1"⟩

private def pair (s : String) : Option (String × String) := do
  let [a,b] := s.splitOn "/" | none
  guard (!a.isEmpty && !b.isEmpty)
  return (a,b)

private def recordKnown (s : String) : Option Nat := do
  let [day,id] := s.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown")
  Rules.SourceTime.parseDate day

def runHomeHealthGroup (args : List String) : IO Unit := do
  let [_,sy,sm,sd,ey,em,ed,cutoff,edition,claim,assessment,history,billType,timing,referral,risk,adls,pdx,sdx,interactions] := args
    | throw <| IO.userError "Expected the dated claim, assessment, FISS history and diagnosis table evidence."
  let result : Option Assignment := do
    let r ← risk.toList.mapM fun c => (String.singleton c).toNat?
    let a ← (adls.splitOn "/").mapM String.toNat?
    let s ← if sdx == "none" then some [] else (sdx.splitOn ",").mapM diagnosis
    let pairs ← if interactions == "none" then some [] else (interactions.splitOn ",").mapM pair
    assign (← sy.toNat?) (← sm.toNat?) (← sd.toNat?) (← ey.toNat?) (← em.toNat?) (← ed.toNat?)
      (← Rules.SourceTime.parseDate cutoff) edition (recordKnown claim) (recordKnown assessment) (recordKnown history)
      billType timing referral r a (← diagnosis pdx) s pairs
  let output := match result with
    | none => Lean.Json.mkObj [("status","unresolved")]
    | some g => Lean.Json.mkObj [("status","classified"),("hipps",.str g.hipps),("functional_points",Lean.toJson g.points),
        ("clinical_group",.str g.clinical),("functional_level",.str g.functional),("comorbidity",.str g.comorbidity)]
  IO.println output.compress
