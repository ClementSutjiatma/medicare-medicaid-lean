import Rules.AdvantageRisk

open Rules.AdvantageRisk

private def natural (s : String) : IO Nat := do
  if s.isEmpty || !s.toList.all Char.isDigit then
    throw <| IO.userError s!"Expected nonnegative whole number, got {s}."
  match s.toNat? with
  | some n => return n
  | none => throw <| IO.userError s!"Invalid number {s}."

private def optionalCents (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  return some (← natural s)

private def rawScore (s : String) : IO (Option Nat) := do
  if s == "unknown" then return none
  match s.splitOn "." with
  | [whole] => return some ((← natural whole) * 10000)
  | [whole, fraction] =>
    if fraction.length > 4 then throw <| IO.userError "Use at most four decimal places for raw scores."
    return some ((← natural whole) * 10000 + (← natural fraction) * 10 ^ (4 - fraction.length))
  | _ => throw <| IO.userError "Use a nonnegative raw score or unknown."

private def population : String → IO Population
  | "community-continuing" => pure .communityContinuing
  | "pace" => pure .pace
  | "esrd" => pure .esrd
  | "new-enrollee" => pure .newEnrollee
  | "frailty" => pure .frailty
  | "institutional" => pure .institutional
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Unrecognized enrollee segment."

private def planClass : String → IO Plan
  | "single-county-standard" => pure .singleCountyStandard
  | "other" => pure .other
  | "unknown" => pure .unknown
  | _ => throw <| IO.userError "Use single-county-standard, other, or unknown."

private def reduced (r : Fraction) : String :=
  let g := Nat.gcd r.numerator r.denominator
  s!"{r.numerator / g}/{r.denominator / g}"

private def riskLabel (risk : Fraction) : String :=
  s!"Part C normalized, blended and coding-adjusted risk factor = {reduced risk}"

def runAdvantageRisk (args : List String) : IO Unit := do
  match args with
  | ["ma-partc-risk-2025", y, m, d, pop, a, b] =>
    match score2025 (← natural y) (← natural m) (← natural d) (← population pop)
        (← rawScore a) (← rawScore b) with
    | .ok risk => IO.println (riskLabel risk)
    | .error reason => IO.println s!"Review required: {repr reason}"
  | ["ma-local-basic-payment-2025", y, m, d, pop, a, b, plan, bid, bench, rebate, credit] =>
    match localPayment (← natural y) (← natural m) (← natural d) (← population pop)
        (← rawScore a) (← rawScore b) (← planClass plan) (← optionalCents bid)
        (← optionalCents bench) (← optionalCents rebate) (← optionalCents credit) with
    | .ok p => IO.println s!"{riskLabel p.riskFactor}; monthly base = {p.baseCents} cents; rebate retained = {p.retainedRebateCents} cents; exact Part C monthly component = {reduced p.totalCents} cents before cash rounding."
    | .error reason => IO.println s!"Review required: {repr reason}"
  | _ => throw <| IO.userError "Unknown Medicare Advantage risk method or incorrect number of inputs."
