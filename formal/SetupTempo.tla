----------------------------- MODULE SetupTempo -----------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES mode, serial, hint, form, pending, bad
vars == <<mode, serial, hint, form, pending, bad>>

\* One folder with fixed track identities. Two beat settings, at most two
\* successive automatic estimates. Manual includes explicitly confirming a
\* number that happens to match a previous estimate.
Empty == [kind |-> "empty", id |-> 0, basis |-> 0]
Manual == [kind |-> "manual", id |-> 0, basis |-> 0]
Auto(n) == [kind |-> "estimate", id |-> n, basis |-> mode]
Current(value) == value = Manual \/ (value = hint /\ value.basis = mode)

Init == /\ mode = 0 /\ serial = 0 /\ hint = Empty
        /\ form = Empty /\ pending = Empty /\ bad = "none"

Switch == /\ mode' = 1 - mode
          /\ UNCHANGED <<serial, hint, form, pending, bad>>

Offer(decisive) ==
    /\ serial < 2 /\ (decisive \/ Omit = "Decisive")
    /\ serial' = serial + 1 /\ hint' = Auto(serial')
    /\ bad' = IF decisive THEN bad ELSE "conflict"
    /\ UNCHANGED <<mode, form, pending>>

\* A retry includes failure or disagreement under unchanged preferences.
Retry ==
    /\ hint # Empty
    /\ hint' = IF hint = Manual \/ Omit = "Retired" THEN hint ELSE Empty
    /\ bad' = IF hint # Manual /\ hint' # Empty THEN "stale retry" ELSE bad
    /\ UNCHANGED <<mode, serial, form, pending>>

UseManual ==
    /\ form' = Manual
    /\ hint' \in {hint, Manual}
    /\ UNCHANGED <<mode, serial, pending, bad>>

Review ==
    /\ hint # Empty /\ (Current(hint) \/ Omit = "Displayed")
    /\ form' = IF form = Manual /\ Omit # "Kept" THEN Manual ELSE hint
    /\ bad' = CASE ~Current(hint) -> "stale offer"
                  [] form = Manual /\ form' # Manual -> "lost manual"
                  [] OTHER -> bad
    /\ UNCHANGED <<mode, serial, hint, pending>>

\* Keep fields visible while saving. Even if the last poll returned a valid
\* estimate, the model or the proposed value may change during a source copy.
Stage ==
    /\ form # Empty /\ pending = Empty
    /\ Current(form) \/ Omit = "Staged"
    /\ pending' = form
    /\ bad' = IF Current(form) THEN bad ELSE "stale form"
    /\ UNCHANGED <<mode, serial, hint, form>>

Finish ==
    /\ pending # Empty
    /\ pending' = Empty
    /\ LET bound == pending = Manual \/ pending = hint
           fresh == pending = Manual \/ pending.basis = mode
           publish == (bound \/ Omit = "Bound") /\ (fresh \/ Omit = "Fresh")
       IN bad' = IF publish /\ ~bound THEN "replaced"
                 ELSE IF publish /\ ~fresh THEN "changed mode" ELSE bad
    /\ UNCHANGED <<mode, serial, hint, form>>

Next == Switch \/ Retry \/ Review \/ UseManual \/ Stage \/ Finish
        \/ \E d \in BOOLEAN : Offer(d)
Decisive == bad # "conflict"
Retired == bad # "stale retry"
Displayed == bad # "stale offer"
Kept == bad # "lost manual"
Staged == bad # "stale form"
Bound == bad # "replaced"
Fresh == bad # "changed mode"
=============================================================================
