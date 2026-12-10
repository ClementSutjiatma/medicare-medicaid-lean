import Rules.ExpeditedDrug

namespace Rules.ExpeditedDrugNotice

open Rules.ExpeditedDrug

inductive Outcome where | favorable | adverse | unknown deriving DecidableEq, BEq

/-- Paragraph (b), for an initial oral notice to the enrollee. Partial denials
belong to the adverse branch. A missing outcome leaves the 2009 trigger open. -/
def oralConfirmation (e : Edition) (outcome : Outcome) : Option Bool :=
  match e, outcome with
  | .modern, _ | .original2009, .adverse => some true
  | .original2009, .favorable => some false
  | .original2009, .unknown => none

/-- All times are elapsed minutes on one established local UTC offset.
An oral notice on day zero has a confirmation mailing deadline on day three. -/
def localDay (receiptMinute elapsed : Nat) := (receiptMinute + elapsed) / 1440

def confirmationDue (oralDay : Nat) := oralDay + 3

def mailedBy (sentDay deadline : Nat) : Bool := sentDay ≤ deadline

def dueDay (receiptMinute oralMinute : Nat) := confirmationDue (localDay receiptMinute oralMinute)

def withinMailDays (receiptMinute oralMinute mailMinute : Nat) : Bool :=
  oralMinute ≤ mailMinute && mailedBy (localDay receiptMinute mailMinute) (dueDay receiptMinute oralMinute)

def appealElements : List String :=
  ["redetermination-right", "standard-process", "expedited-process", "expedited-request-right",
   "expedited-conditions", "remaining-appeal-process"]

def contentElements (e : Edition) (o : Outcome) : List String :=
  match e, o with
  | .original2009, .adverse =>
    ["specific-reasons", "understandable"] ++ appealElements ++ ["other-cms-requirements"]
  | .original2009, _ => ["specific-reasons", "understandable"]
  | .modern, .favorable => ["approval-conditions", "readable", "understandable"]
  | .modern, .adverse =>
    ["approved-language", "readable", "understandable", "specific-denial-reasons"] ++ appealElements
  | .modern, .unknown => ["readable", "understandable"]

theorem favorableConfirmationChanged :
    oralConfirmation .original2009 .favorable = some false ∧
    oralConfirmation .modern .favorable = some true := by decide

theorem thirdDayIncludesItsLastMinute :
    withinMailDays 1439 0 (3*1440) = true ∧ withinMailDays 1439 0 (3*1440+1) = false := by decide

theorem earlyOralHasMoreThanSeventyTwoHours :
    withinMailDays 0 0 (3*1440+1439) = true ∧ withinMailDays 0 0 (4*1440) = false := by decide

theorem favorableContentChanges :
    (contentElements .original2009 .favorable).contains "specific-reasons" = true ∧
    (contentElements .modern .favorable).contains "approval-conditions" = true := by decide

end Rules.ExpeditedDrugNotice
