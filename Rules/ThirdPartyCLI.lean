import Rules.ThirdParty
import Rules.SourceTime
open Rules.ThirdParty Std.Time

private def fact : String → IO (Option Bool)
  | "yes" => pure (some true) | "no" => pure (some false) | "unknown" => pure none
  | _ => throw <| IO.userError "Use yes, no or unknown."

private def cents (s : String) : IO Nat := do
  let some n := s.toNat? | throw <| IO.userError "Expected whole nonnegative cents."
  return n

private def primary : String → IO Primary
  | "probable-unresolved" => pure .probableUnresolved
  | "no-probable-liability" => pure .noProbableLiability
  | "benefits-unavailable" => pure .benefitsUnavailable
  | "unknown" => pure .unknown
  | s => return .adjudicated (← cents s)

private def service : String → IO Service
  | "ordinary" => pure .ordinary | "prenatal" => pure .prenatal
  | "preventive-pediatric" => pure .preventivePediatric | "other" => pure .other
  | _ => throw <| IO.userError "Unknown service category."

private def policy : String → IO PediatricPolicy
  | "immediate" => pure .immediate | "verified-90-day-election" => pure .validNinetyDayElection
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unknown pediatric state election."

private def dateValue (s : String) : IO PlainDate := do
  unless (Rules.SourceTime.parseDate s).isSome do throw <| IO.userError "Invalid civil date."
  match PlainDate.fromSQLDateString s with
  | .ok day => pure day
  | .error desc => throw <| IO.userError desc

private def optionalDate (s : String) : IO (Option PlainDate) := do
  if s == "unknown" then return none
  return some (← dateValue s)

private def inquiryEvidence (s : String) : IO (Option (Option PlainDate)) := do
  if s == "unknown" then return none
  if s == "none" then return some none
  return some (some (← dateValue s))

private def formEvidence (s : String) : IO (Option (Option PlainDate)) := do
  if s == "yes" || s == "unknown" then return none
  if s == "no" then return some none
  return some (some (← dateValue s))

private def group : String → IO RecoveryGroup
  | "trauma" => pure .trauma | "pediatric-or-title-iv-d" => pure .pediatricOrTitleIVD
  | "other" => pure .other
  | _ => throw <| IO.userError "Unknown monthly group."

def runThirdParty (args : List String) : IO Unit := do
  match args with
  | ["medicaid-prenatal-tpl-transition", y,m,d, fee, payer, facts] =>
    IO.println (repr (prenatalTransition (← dateValue (y++"-"++m++"-"++d)) (← cents fee) (← primary payer) (← fact facts)))
  | ["medicaid-ffs-third-party", y,m,d, kind, fee, payer, statePolicy, first, unpaid, facts] =>
    IO.println (repr (currentClaim (← dateValue (y++"-"++m++"-"++d)) (← service kind) (← cents fee) (← primary payer)
        (← policy statePolicy) (← optionalDate first) (← fact unpaid) (← fact facts)))
  | ["ms-medicaid-tpl-override", y,m,d, first, inquiry, fee, unanswered, form, facts] =>
    IO.println (repr (msOverride (← dateValue (y++"-"++m++"-"++d)) (← optionalDate first) (← inquiryEvidence inquiry)
        (← cents fee) (← fact unanswered) (← formEvidence form) (← fact facts)))
  | ["ms-medicaid-tpl-patient-limit", y,m,d, fee, paid, liability, sharing, facts] =>
    let liable ← if liability == "unknown" then pure none else some <$> cents liability
    IO.println (repr (msPatientLimit (← dateValue (y++"-"++m++"-"++d)) (← cents fee) (← cents paid) liable
      (← cents sharing) (← fact facts)))
  | ["ms-medicaid-tpl-recovery", y,m,d, kind, amounts, complete, tags] =>
    let rows ← (amounts.splitOn ",").mapM cents
    IO.println (repr (msRecovery (← dateValue (y++"-"++m++"-"++d)) (← group kind) rows (← fact complete) (← fact tags)))
  | _ => throw <| IO.userError "Unknown Medicaid third-party method or incorrect number of inputs."
