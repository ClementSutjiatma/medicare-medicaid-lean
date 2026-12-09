import Std.Time

namespace Rules.ThirdParty
open Std.Time

/-- Agency findings, established at claim filing, differ from a missing record in a review. -/
inductive Primary where
  | probableUnresolved | noProbableLiability | benefitsUnavailable
  | adjudicated (paidCents : Nat) | unknown
  deriving DecidableEq, Repr

inductive Service where | ordinary | prenatal | preventivePediatric | other
  deriving DecidableEq, Repr
inductive PediatricPolicy where | immediate | validNinetyDayElection | unknown
  deriving DecidableEq, Repr
inductive Route where
  | payAndSeekRecovery (stateCents : Nat)
  | paySchedule (stateCents : Nat)
  | paySecondary (primaryCents stateCents : Nat)
  | returnForPrimary | withinPrimaryWindow | reviewRecord
  deriving DecidableEq, Repr

def elapsed (start finish : PlainDate) : Int :=
  finish.toDaysSinceUNIXEpoch.toInt - start.toDaysSinceUNIXEpoch.toInt

/-- Initial Medicaid claim for an otherwise covered fee-for-service line, with a verified
net Medicaid fee, no patient cost sharing or further primary payers. A confirmed
substantive zero-payment adjudication is distinct from an outstanding or procedural denial. -/
def ordinary (fee : Nat) : Primary → Route
  | .probableUnresolved => .returnForPrimary
  | .noProbableLiability | .benefitsUnavailable => .paySchedule fee
  | .adjudicated paid => .paySecondary paid (fee - paid)
  | .unknown => .reviewRecord

/-- Same-day service, filing and processing on either side of the 2018 change.
Before February 9 the special route concerns an unpaid claim with a probable payer. -/
def prenatalTransition (atDay : PlainDate) (fee : Nat) (primary : Primary) (standard : Option Bool) : Route :=
  if standard != some true || elapsed date("2018-01-01") atDay < 0 || elapsed date("2018-04-01") atDay ≥ 0 then .reviewRecord
  else if elapsed date("2018-02-09") atDay < 0 && primary == .probableUnresolved then .payAndSeekRecovery fee
  else if elapsed date("2018-02-09") atDay < 0 then .reviewRecord
  else ordinary fee primary

private def reviewedOn (day first afterLast : PlainDate) : Bool :=
  elapsed first day ≥ 0 && elapsed day afterLast > 0

def msReviewed (day : PlainDate) : Bool :=
  reviewedOn day date("2020-12-01") date("2021-04-01")

/-- The primary status is the agency's finding, while unpaidThroughProcessing
confirms the continuing absence of a payment on this line. A positive pediatric
primary disposition requires review under the applicable state payment policy. -/
def currentClaim (processing : PlainDate) (kind : Service) (fee : Nat) (primary : Primary)
    (policy : PediatricPolicy) (firstFiling : Option PlainDate)
    (unpaidThroughProcessing standard : Option Bool) : Route := Id.run do
  if standard != some true || kind == .other ||
      !reviewedOn processing date("2025-10-01") date("2026-01-01") then return .reviewRecord
  if firstFiling.any (fun first => elapsed first processing < 0) then return .reviewRecord
  match primary, unpaidThroughProcessing with
  | .adjudicated paid, some true => if paid > 0 then return .reviewRecord
  | .adjudicated 0, some false | .probableUnresolved, some false
  | .noProbableLiability, some false | .benefitsUnavailable, some false => return .reviewRecord
  | _, _ => pure ()
  if kind != .preventivePediatric then return ordinary fee primary
  match primary with
  | .adjudicated paid => return if paid == 0 then ordinary fee primary else .reviewRecord
  | .probableUnresolved =>
    if unpaidThroughProcessing != some true then return .reviewRecord
    match policy with
    | .immediate => return .payAndSeekRecovery fee
    | .unknown => return .reviewRecord
    | .validNinetyDayElection =>
      let some start := firstFiling | return .reviewRecord
      if elapsed date("2019-10-01") start < 0 then return .reviewRecord
      return if elapsed start processing ≤ 90 then .withinPrimaryWindow else .payAndSeekRecovery fee
  | _ => return ordinary fee primary

inductive Override where
  | awaitResponse | writtenInquiryRequired | awaitSixtyDays | reviewDayBoundary
  | eligibleToFileOverride | payUnderServicePolicyAndRefer (stateCents : Nat)
  | reviewRecord
  deriving Repr, DecidableEq

/-- MS attachment 4.22-B, no response on an otherwise covered, non-exception claim.
The inquiry is dated evidence; the filed form is independently attested for this claim.
This method prices the no-cost-sharing branch from its verified net fee. -/
def msOverride (processing : PlainDate) (billed : Option PlainDate) (inquiry : Option (Option PlainDate))
    (fee : Nat) (unanswered : Option Bool) (formFiled : Option (Option PlainDate)) (standard : Option Bool) : Override := Id.run do
  if !msReviewed processing || standard != some true || unanswered != some true then return .reviewRecord
  let some first := billed | return .reviewRecord
  let days := elapsed first processing
  if days < 0 || elapsed date("2020-11-20") first < 0 then return .reviewRecord
  let some inquiry := inquiry | return .reviewRecord
  if let some sent := inquiry then
    if elapsed first sent ≤ 30 || elapsed sent processing < 0 then return .reviewRecord
  if let some (some filed) := formFiled then
    let some sent := inquiry | return .reviewRecord
    if elapsed first filed ≤ 60 || elapsed sent filed < 0 || elapsed filed processing < 0 then return .reviewRecord
  if days < 30 then return .awaitResponse
  if days == 30 then return .reviewDayBoundary
  if inquiry.isNone then return .writtenInquiryRequired
  if days < 60 then return .awaitSixtyDays
  if days == 60 then return .reviewDayBoundary
  return match formFiled with
    | some none => .eligibleToFileOverride
    | some (some _) => .payUnderServicePolicyAndRefer fee
    | none => .reviewRecord

structure PatientLimit where
  maximumCollectibleCents : Nat
  medicaidIfZeroCostSharing : Option Nat
  deriving Repr, DecidableEq

/-- Attachment 4.22-B p. 1A. The state-plan amount includes approved cost sharing.
The federal secondary payment rule directly prices a line here only when cost sharing is zero. -/
def msPatientLimit (processing : PlainDate) (schedule primary : Nat) (liability : Option Nat)
    (approvedSharing : Nat) (standard : Option Bool) : Option PatientLimit := do
  if !msReviewed processing || standard != some true || approvedSharing > schedule then none else
  let liable ← liability
  if primary > liable then none
  else if primary < liable then
    -- Unpaid liability may change the amount still payable by the state.
    if liable ≥ schedule || approvedSharing == 0 then
      some ⟨0, if approvedSharing == 0 && primary ≥ schedule then some 0 else none⟩
    else none
  else some ⟨min approvedSharing (schedule - primary),
    if approvedSharing == 0 then some (schedule - primary) else none⟩

theorem primary_satisfies_state_ceiling (processing : PlainDate) (window : msReviewed processing = true)
    (schedule primary share : Nat) (paid : schedule ≤ primary) (ok : share ≤ schedule) :
    (msPatientLimit processing schedule primary (some primary) share (some true)).map
      PatientLimit.maximumCollectibleCents = some 0 := by
  simp [msPatientLimit, window, Nat.not_lt_of_ge ok, Nat.sub_eq_zero_of_le paid]

inductive RecoveryGroup where | trauma | pediatricOrTitleIVD | other
  deriving Repr, DecidableEq
inductive Recovery where | pursueTrauma | issueMonthlyInvoice | belowThreshold | reviewRecord
  deriving Repr, DecidableEq

/-- One complete beneficiary-month of qualifying paid claims. Pediatric/IV-D
invoicing additionally requires third-party flags and no primary amount on each line. -/
def msRecovery (monthClose : PlainDate) (group : RecoveryGroup) (paid : List Nat) (complete tagsAndNoAmount : Option Bool) : Recovery :=
  if !msReviewed monthClose || complete != some true || (monthClose.addDays 1).month == monthClose.month then .reviewRecord
  else match group with
    | .trauma => if paid.sum ≥ 25000 then .pursueTrauma else .belowThreshold
    | .pediatricOrTitleIVD =>
      if tagsAndNoAmount != some true then .reviewRecord
      else if paid.sum ≥ 10000 then .issueMonthlyInvoice else .belowThreshold
    | .other => .reviewRecord

theorem prenatal_boundary (amount : Nat) :
    prenatalTransition date("2018-02-08") amount .probableUnresolved (some true) = .payAndSeekRecovery amount ∧
    prenatalTransition date("2018-02-09") amount .probableUnresolved (some true) = .returnForPrimary := by
  constructor <;> rfl

theorem secondary_limited (fee paid : Nat) :
    ordinary fee (.adjudicated paid) = .paySecondary paid (fee - paid) ∧ fee - paid ≤ fee :=
  ⟨rfl, Nat.sub_le _ _⟩

theorem pediatric_clock :
    currentClaim date("2025-12-30") .preventivePediatric 10000 .probableUnresolved
      .validNinetyDayElection (some date("2025-10-01")) (some true) (some true) = .withinPrimaryWindow ∧
    currentClaim date("2025-12-31") .preventivePediatric 10000 .probableUnresolved
      .validNinetyDayElection (some date("2025-10-01")) (some true) (some true) = .payAndSeekRecovery 10000 := by decide

theorem override_requires_record :
    msOverride date("2021-02-01") (some date("2020-12-01")) (some none) 10000 (some true) (some (some date("2021-02-01"))) (some true)
      = .reviewRecord ∧
    msOverride date("2021-02-01") (some date("2020-12-01")) (some (some date("2021-01-04")))
      10000 (some true) (some (some date("2021-02-01"))) (some true) = .payUnderServicePolicyAndRefer 10000 := by decide

theorem recovery_thresholds :
    msRecovery date("2021-01-31") .trauma [15000, 10000] (some true) none = .pursueTrauma ∧
    msRecovery date("2021-01-31") .trauma [15000, 9999] (some true) none = .belowThreshold ∧
    msRecovery date("2021-01-31") .pediatricOrTitleIVD [6000,4000] (some true) (some true) = .issueMonthlyInvoice ∧
    msRecovery date("2021-01-31") .pediatricOrTitleIVD [6000,4000] (some true) none = .reviewRecord := by decide

example : msRecovery date("2021-01-30") .trauma [25000] (some true) none = .reviewRecord := by decide

theorem unpaid_through_processing_required :
    currentClaim date("2025-12-31") .preventivePediatric 10000 .probableUnresolved .validNinetyDayElection
      (some date("2025-10-01")) none (some true) = .reviewRecord := by decide

theorem early_override_does_not_mature :
    msOverride date("2021-02-01") (some date("2020-12-01")) (some (some date("2021-01-04"))) 10000
      (some true) (some (some date("2021-01-11"))) (some true) = .reviewRecord := by decide

theorem unpaid_primary_liability_bars_collection :
    (msPatientLimit date("2021-02-01") 10000 9600 (some 10000) 500 (some true)).map
      PatientLimit.maximumCollectibleCents = some 0 := by decide

end Rules.ThirdParty
