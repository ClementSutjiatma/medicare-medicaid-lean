import Lean.Data.Json
import Rules.WisconsinCostSharing

namespace Rules.WisconsinCostSharingCLI
open Lean Rules.SourceTime Rules.WisconsinCostSharing

private def nat (s : String) : Except String Nat :=
  s.toNat?.elim (.error "Expected whole nonnegative cents.") pure

private def amount (s : String) : Except String (Option Nat) := do
  if s == "unknown" then return none
  return some (← nat s)

private def gate : String → Except String Gate
  | "yes" => pure .yes | "no" => pure .no | "unknown" => pure .unknown
  | _ => .error "Use yes, no, or unknown for documented visit conditions."

private def category (s : String) : Except String Coverage := do
  match s.splitOn "/" with
  | ["income", i, p] =>
    let poverty ← nat p
    if poverty == 0 then throw "The poverty guideline must be positive."
    return .ordinary (← nat i) poverty
  | ["group-b", n] => return .waiverB (← nat n)
  | ["ssi"] => return .ssi
  | ["exempt"] => return .exempt
  | ["outside"] => return .outside
  | _ => throw "Supply a documented coverage group and its required monetary inputs."

private def day (s : String) : Except String Nat :=
  (parseDate s).elim (.error "Expected a valid YYYY-MM-DD date.") pure

private def review (args : List String) : Except String Json := do
  let method :: year :: month :: dom :: asOf :: mode :: record :: facts := args |
    throw "Missing method, date, cutoff or evidence record."
  let service ← day (String.intercalate "-" [year,month,dom])
  let cutoff ← day asOf
  let observation ← day record
  if mode != "stipulated" && mode != "documented" then throw "Identify the facts as stipulated or documented."
  if observation > cutoff then throw "The supporting facts were unavailable by the cutoff."
  if mode == "documented" && observation < service then throw "A completed service requires a later or same-day record."
  let common : List (String × Json) := [("facts",toJson mode),("record_available_by",toJson record)]
  if method == "wi-medicaid-2020-copay-refund" then
    let [scope, through, d, r, c, b, dDue, rDue] := facts | throw "Supply both complete cash histories or mark unknown balances."
    if scope != "affected-wi-ffs" || service < 20200701 || service > 20201101 then throw "Outside the verified suspension."
    let throughDay ← day through
    if throughDay < service || throughDay > observation then throw "Ledger history must cover the service and end by its observation."
    let ledger : RefundRecord := ⟨← amount d, ← amount r, ← amount c, ← amount b, ← amount dDue, ← amount rDue⟩
    if !validRefund ledger then throw "The cumulative amounts contradict the same-claim ledger."
    if throughDay < 20210630 && (ledger.deductedByDeadline.isSome || ledger.restoredByDeadline.isSome) then throw "The June 30 deadline is beyond the available ledger."
    if throughDay == 20210630 && (!consistent ledger.restored ledger.restoredByDeadline || !consistent ledger.deducted ledger.deductedByDeadline) then throw "Deadline and closing entries disagree."
    return Json.mkObj (common ++ [("status",toJson "refund-review"),("corrected_member_liability_cents",toJson (0 : Nat)),
      ("provider_reimbursement_outstanding_cents",toJson (balance ledger.deducted ledger.restored)),
      ("member_refund_outstanding_cents",toJson (balance ledger.collected ledger.returned)),
      ("provider_agreement_deadline","2021-06-30"),
      ("provider_deduction_unrestored_at_deadline_cents",toJson (balance ledger.deductedByDeadline ledger.restoredByDeadline)),
      ("member_refund_deadline",Json.null)])
  if service < 20201102 || service >= 20210101 then throw "Outside the reviewed post-suspension 2020 window."
  if method == "wi-medicaid-2020-copay-limit" then
    let [person, partner, premium, prior, reached] := facts | throw "Supply the monthly limit inputs."
    let member ← category person
    let spouse ← category partner
    let some tier := memberLimit member spouse | throw "No limit established by the reviewed method for this program."
    let allocated ← nat premium
    let used ← nat prior
    let latch ← gate reached
    let limit := tier - allocated
    let headroom := if latch == .yes || used ≥ limit then some 0 else if latch == .unknown then none else some (limit - used)
    return Json.mkObj (common ++ [("status",toJson "monthly-limit"),("allocated_tier_before_premium_cents",toJson tier),
      ("member_limit_after_premium_cents",toJson limit),("remaining_copay_room_cents",toJson headroom),
      ("prior_incurred_above_limit_cents",toJson (used - limit))])
  if method == "wi-badgercare-2020-ed-copay" then
    let scope :: remaining :: flags := facts | throw "Missing emergency visit evidence."
    if scope != "badgercare-ffs-facility" || flags.length != 10 then throw "Only the documented BadgerCare fee-for-service facility pathway is reviewed."
    let conditions ← flags.mapM gate
    let charge := emergencyCopay conditions (← amount remaining)
    return Json.mkObj (common ++ [("status",toJson (if charge.isSome then "special-copay-reviewed" else "unresolved")),
      ("maximum_special_ed_copay_cents",toJson charge),("may_refuse_treatment_for_nonpayment",false),("actual_collected_cents",Json.null)])
  throw "Unknown Wisconsin cost-sharing method."

def run (args : List String) : IO Unit :=
  IO.println (match review args with | .ok v => v | .error why => Json.mkObj [("status","unresolved"),("reason",toJson why)]).compress

end Rules.WisconsinCostSharingCLI
