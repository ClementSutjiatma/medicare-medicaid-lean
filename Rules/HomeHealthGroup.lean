import Rules.SourceTime

namespace Rules.HomeHealthGroup

/-- A diagnosis resolved against the PDX/SDX tables of the selected CMS grouper edition. -/
structure Dx where
  clinical : String
  subchapter : String
  comorbidity : String
  low : Bool
  promotes : Bool
  validPrincipal : Bool
  deriving Repr, DecidableEq

def thresholds : String → Option (Nat × Nat)
  | "A" => some (28,44) | "B" => some (33,50) | "C" => some (32,49) | "D" => some (29,53)
  | "E" => some (29,44) | "F" => some (28,45) | "G" | "H" | "I" => some (27,41)
  | "J" => some (32,48) | "K" => some (31,45) | "L" => some (32,45) | _ => none

def functionalScore (risk adls : List Nat) : Option Nat := do
  guard (risk.length == 10 && risk.all (· ≤ 1))
  let yes := (risk.take 9).sum
  guard ((risk[9]? == some 1) == (yes == 0))
  let tables : List (List Nat) := [[0,0,3,3], [0,0,5,5], [0,0,3,11], [0,0,3,10,10,18,18],
    [0,0,5,5,5], [0,1,4,4,4,4], [0,0,6,2,18,18,18]]
  guard (adls.length == tables.length)
  let points ← (tables.zip adls).mapM (fun (table, n) => table[n]?)
  return points.sum + if (risk.take 7).sum ≥ 4 then 12 else 0

def functionalLevel (group : String) (score : Nat) : Option String := do
  let (low, high) ← thresholds group
  return if score ≤ low then "A" else if high ≤ score then "C" else "B"

def adjustment (principal : Dx) (secondaries : List Dx) (pairs : List (String × String)) : String :=
  let eligible := secondaries.filter (fun d => d.subchapter != principal.subchapter && d.comorbidity != "No_group")
  let names := eligible.map Dx.comorbidity
  if pairs.any (fun (a,b) => names.contains a && names.contains b) then "3"
  else if eligible.any Dx.low then "2" else "1"

structure Assignment where
  hipps : String
  points : Nat
  clinical : String
  functional : String
  comorbidity : String
  deriving Repr, DecidableEq

private def ordinal (month day : Nat) := ([0,31,59,90,120,151,181,212,243,273,304,334][month-1]?.getD 0) + day

def assign (sy sm sd ey em ed cutoff : Nat) (edition : String) (claim assessment timingRecord : Option Nat)
    (billType timing referral : String) (risk adls : List Nat) (pdx : Dx) (sdx : List Dx)
    (pairs : List (String × String)) : Option Assignment := do
  guard (billType == "0329" || billType == "0327")
  guard (sy == 2025 && ey == 2025 && Rules.Enrollment.validDate sy sm sd && Rules.Enrollment.validDate ey em ed)
  guard (ordinal sm sd ≤ ordinal em ed && ordinal em ed < ordinal sm sd + 30)
  guard (edition == (if sm < 10 then "06025" else "06125"))
  let claimKnown ← claim
  guard (ey * 10000 + em * 100 + ed ≤ claimKnown && claimKnown ≤ cutoff &&
    (← assessment) ≤ cutoff && (← timingRecord) ≤ cutoff)
  guard (pdx.validPrincipal && sdx.length ≤ 24)
  let (principal, secondary) := match sdx with
    | first :: tail => if first.promotes then (first,tail) else (pdx,sdx)
    | [] => (pdx,[])
  guard principal.validPrincipal
  let admission ← match timing, referral with
    | "early","community" => some "1" | "early","61" | "early","62" => some "2"
    | "late","community" => some "3" | "late","61" | "late","62" => some "4"
    | _,_ => none
  let score ← functionalScore risk adls
  let level ← functionalLevel principal.clinical score
  let co := adjustment principal secondary pairs
  return ⟨admission ++ principal.clinical ++ level ++ co ++ "1", score, principal.clinical, level, co⟩

theorem behavioral_threshold : functionalLevel "F" 44 = some "B" ∧ functionalLevel "F" 45 = some "C" := by decide

theorem score_uses_first_seven_risks :
    functionalScore [1,1,1,0,0,0,0,1,1,0] [0,0,0,0,0,0,0] = some 0 ∧
    functionalScore [1,1,1,1,0,0,0,0,0,0] [0,0,0,0,0,0,0] = some 12 := by decide

theorem same_subchapter_no_comorbidity (p s : Dx) (h : s.subchapter = p.subchapter) :
    adjustment p [s] [] = "1" := by simp [adjustment, h]

end Rules.HomeHealthGroup
