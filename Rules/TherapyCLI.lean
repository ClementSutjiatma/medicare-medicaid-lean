import Rules.OutpatientTherapy

open Rules.OutpatientTherapy

private def observation (s : String) := do
  let [d,id] := s.splitOn "/" | none
  guard (!id.trim.isEmpty && id != "unknown")
  Rules.SourceTime.parseDate d

private def visible (s : String) (event cutoff : Nat) :=
  ((observation s).map (fun d => decide (event ≤ d ∧ d ≤ cutoff))).getD false

private def packed (y m d : String) := y.toNat?.getD 0*10000+m.toNat?.getD 0*100+d.toNat?.getD 0

private def line (text : String) : Option Line := do
  let [id,code,disc,qty,full,reduced,pe,charge,kx,assist,need,abn] := text.splitOn "/" | none
  guard (kx == "yes" || kx == "no")
  return ⟨id,code,disc,← qty.toNat?,← full.toNat?,← reduced.toNat?,← pe.toNat?,← charge.toNat?,kx=="yes",assist,need,abn⟩

def runTherapy2025 (args : List String) : IO Unit := do
  let _ :: y :: m :: d :: cut :: processed :: setting :: payer :: patient :: claim :: snapshot :: completeness ::
      priorPt :: priorOt :: deductible :: winner :: [raw] := args | throw <| IO.userError "Expected one dated therapy claim and reconciled annual balances."
  let service := packed y m d
  let result : Option Lean.Json := do
    let processing ← Rules.SourceTime.parseDate processed
    let cutoff ← Rules.SourceTime.parseDate cut
    guard (service/10000 == 2025 && service ≤ processing && processing ≤ cutoff && visible claim service cutoff &&
      visible snapshot processing cutoff && payer == "primary" && ["qmb","not-qmb","unknown"].contains patient)
    let amounts : Opening := ⟨← priorPt.toNat?,← priorOt.toNat?,← deductible.toNat?⟩
    return calculate setting completeness patient winner amounts (← (raw.splitOn ",").mapM line)
  IO.println (result.getD (Lean.Json.mkObj [("status","opening_balance_claim_date_or_payer_unresolved"),("lines",.null)])).compress

def runTherapyRecovery (args : List String) : IO Unit := do
  let [_,y,m,d,cut,denied,proc,record,reason,modifier,kind,ability,brought] := args | throw <| IO.userError "Expected dated historical claim reprocessing facts."
  let result := recovery (packed y m d) ((Rules.SourceTime.parseDate denied).getD 0) ((Rules.SourceTime.parseDate proc).getD 0) ((Rules.SourceTime.parseDate cut).getD 0)
    (observation record) reason modifier kind ability brought
  IO.println (Lean.Json.mkObj [("status",.str result),("revised_payment_cents",.null)]).compress
