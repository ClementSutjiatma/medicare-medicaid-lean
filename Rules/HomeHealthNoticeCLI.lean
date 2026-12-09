import Rules.HomeHealthNotice
import Rules.HomeHealthCLI
import Lean.Data.Json

open Rules.HomeHealthNotice Rules.HomeHealthValue

private def recordDate (s : String) : Option Nat := do
  let [day,id] := s.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown")
  Rules.SourceTime.parseDate day

private def packed (y m d : String) : Option Nat := do return (← y.toNat?)*10000+(← m.toNat?)*100+(← d.toNat?)

/-- Amounts are optional adjudicated FISS line allocations after the Pricer value adjustment.
A missing allocation does not prevent pricing if the whole discipline is payable or excluded. -/
private def visitData (raw amounts : String) (useAmounts : Bool) : Option (List Visit) := do
  let lines := raw.splitOn ","
  let allocated := if useAmounts then amounts.splitOn "," else List.replicate lines.length "unknown"
  guard (allocated.length == lines.length)
  (lines.zip allocated).mapM fun (line,value) => do
    let [d,kind,_] := line.splitOn "/" | none
    let n ← Rules.SourceTime.parseDate d
    return ⟨n,kind,value.toNat?⟩

def runHomeHealthNotice (args : List String) : IO Unit := do
  let _ :: sy :: sm :: sd :: ey :: em :: ed :: cy :: cm :: cd :: cutoff :: admission :: billType :: mode :: receipt ::
      evidence :: decision :: decisionRecord :: allocation :: allocationRecord ::
      ccn :: pccn :: psc :: status :: publicF :: psfF :: perf :: year :: factorKnown :: rest := args
    | throw <| IO.userError "Expected an accepted admission notice or documented purged-file match."
  let [_,_,_,_,_,lineString,first,_,_,_,_,_,_] := rest | throw <| IO.userError "Missing underlying home health claim."
  let some cut := Rules.SourceTime.parseDate cutoff | throw <| IO.userError "Invalid review cutoff."
  let group := evaluateHomeHealthOutlierArgs ([sy,sm,sd,ey,em,ed,cutoff] ++ rest)
  let raw ← group
  let factor : AgencyFactor := ⟨ccn,pccn,psc,status,publicF.toNat?,psfF.toNat?,perf.toNat?.getD 0,
    year.toNat?.getD 0,Rules.SourceTime.parseDate factorKnown⟩
  let result : Lean.Json := Id.run do
    let some underlying := raw | return Lean.Json.mkObj [("status","claim_unresolved")]
    let some f := resolveFactor factor cut | return Lean.Json.mkObj [("status","agency_factor_unresolved")]
    let n : Option Notice := do
      notice (← Rules.SourceTime.parseDate admission) (← packed sy sm sd) (← packed ey em ed) (← packed cy cm cd)
        cut billType mode (Rules.SourceTime.parseDate receipt) (recordDate evidence) decision (recordDate decisionRecord)
    let some n := n | return Lean.Json.mkObj [("status","notice_or_exception_unresolved")]
    let useAmounts := ((recordDate allocationRecord).map (fun d =>
      decide ((packed cy cm cd).getD (cut+1) ≤ d ∧ d ≤ cut))).getD false
    let some visits := visitData lineString allocation useAmounts | return Lean.Json.mkObj [("status","visit_allocation_unresolved")]
    let pay := price underlying f n first visits ((Rules.SourceTime.parseDate receipt).getD 0)
    return Lean.Json.mkObj [("status",.str pay.status),("notice_status",.str n.kind),("nonpayable_days",Lean.toJson n.days),
      ("qf_reduction_cents",Lean.toJson pay.qf),("gross_cents",Lean.toJson pay.gross),("pricer_qv_cents",Lean.toJson pay.pricerQV),
      ("beneficiary_liability_for_late_filing_cents",Lean.toJson (0:Nat)),
      ("admission_deadline_reading_cents",Lean.toJson pay.sourceAmount),("standalone_pricer_reading_cents",Lean.toJson pay.softwareAmount)]
  IO.println result.compress
