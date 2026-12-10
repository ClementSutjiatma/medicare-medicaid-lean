import Rules.PharmacyClaim

open Rules.PharmacyClaim

private def nonnegative (s : String) : IO Nat :=
  match s.toNat? with
  | some n => pure n
  | none => throw <| IO.userError s!"Expected a whole nonnegative number, received {s}."

private def parsePrice (s : String) : IO Price := do
  if s == "none" then return .absent
  if s == "nonbinding" then return .nonbinding
  if s == "unknown" then return .unknown
  match s.splitOn "." with
  | [whole] => return .known ((← nonnegative whole) * 1000000)
  | [whole, fraction] =>
    unless fraction.length > 0 && fraction.length ≤ 6 do
      throw <| IO.userError "Use a USD unit rate with up to six decimal places."
    return .known ((← nonnegative whole) * 1000000 + (← nonnegative fraction) * 10 ^ (6 - fraction.length))
  | _ => throw <| IO.userError "Use a USD unit rate, none (verified absent), nonbinding, or unknown."

private def submittedCharge (s : String) : IO SubmittedCharge := do
  if s == "blank" then return .blank
  if s == "unknown" then return .unknown
  return .amount (← nonnegative s)

private def cents (s : String) : IO (Option Nat) := do
  if s == "unknown" || s == "blank" then return none
  return some (← nonnegative s)

private def parseTier (s : String) : IO Tier := do
  if s == "attested-low" then return .confirmedLow
  if s == "assigned-standard" then return .assignedStandard
  if s == "unknown" then return .unknown
  match s.splitOn ":" with
  | ["attested", n] => return .priorYearAttested (← nonnegative n)
  | _ => throw <| IO.userError "Use attested-low, assigned-standard, attested:claim-count or unknown."

private def parsePharmacy : String → IO Pharmacy
  | "ordinary-retail" => pure .ordinaryRetail
  | "other-payer" | "payer-unknown" => pure .otherPayer
  | "other" | "340b" => pure .otherRoute
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use ordinary-retail, other-payer, payer-unknown, 340b, other or unknown."

private def fetchNadac (ndc : String) : IO NADAC := do
  unless ndc.length == 11 && ndc.toList.all Char.isDigit do
    throw <| IO.userError "NDC must have 11 digits including leading zeros."
  let call ← IO.Process.output {
    cmd := "python3",
    args := #["-c", "import sys; sys.path.insert(0, 'scripts'); from pharmacy_claim import lookup_for_lean; print(lookup_for_lean(sys.argv[1]))", ndc] }
  unless call.exitCode == 0 do throw <| IO.userError s!"NADAC evidence lookup failed. {call.stderr.trim}"
  match call.stdout.trim with
  | "absent" => return .verifiedMissing
  | "other-row" => return .otherRow
  | "unresolved" => return .unresolved
  | result => return .published (← nonnegative result)

def runPharmacyClaim (args : List String) : IO Unit := do
  match args with
  | ["ca-medi-cal-retail-rx-20250723", y, m, d, ndc, qty, pharmacy, tier, wac, ful, maic, usual, gross] =>
    let year ← nonnegative y
    let month ← nonnegative m
    let day ← nonnegative d
    let route ← parsePharmacy pharmacy
    let rate ← if year == 2025 && month == 7 && day == 23 && route == .ordinaryRetail
      then fetchNadac ndc else pure NADAC.unresolved
    let result := retail year month day (← nonnegative qty) route (← parseTier tier) rate
      (← parsePrice wac) (← parsePrice ful) (← parsePrice maic) (← submittedCharge usual) (← cents gross)
    IO.println s!"Medi-Cal Rx for {ndc}. Prices in millionths of USD, professionalFeeCents and exactAllowedCents in cents: {repr result}"
  | _ => throw <| IO.userError "Expected method, service Y/M/D, NDC, quantity, pharmacy, tier, WAC, FUL, MAIC, U&C cents and gross due cents."
