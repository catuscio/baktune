----------------------------- MODULE Evidence ------------------------------
EXTENDS Naturals

\* One evaluation packet. The two sides are mandatory. hasPower abstracts
\* the independent-unit test, not the count of attempts. A decision is final
\* for this invocation only. The model checks no floating-point arithmetic.
CONSTANTS CheckPair, CheckSafe, CheckLoss, CheckGain, CheckScope, CheckHashes
VARIABLES seen, safe, lost, gain, heldout, hasPower, changed, promoted
vars == <<seen, safe, lost, gain, heldout, hasPower, changed, promoted>>

Init == /\ seen = {}
        /\ safe \in BOOLEAN
        /\ lost \in BOOLEAN
        /\ gain \in BOOLEAN
        /\ heldout \in BOOLEAN
        /\ hasPower \in BOOLEAN
        /\ changed = FALSE
        /\ promoted = FALSE

Record(side) ==
    /\ side \notin seen
    /\ seen' = seen \cup {side}
    /\ UNCHANGED <<safe, lost, gain, heldout, hasPower, changed, promoted>>

Change ==
    /\ ~changed /\ changed' = TRUE
    /\ UNCHANGED <<seen, safe, lost, gain, heldout, hasPower, promoted>>

Promote ==
    /\ (~CheckPair \/ seen = {"base", "candidate"})
    /\ (~CheckSafe \/ safe)
    /\ (~CheckLoss \/ ~lost)
    /\ (~CheckGain \/ gain)
    /\ (~CheckScope \/ (heldout /\ hasPower))
    /\ (~CheckHashes \/ ~changed)
    /\ promoted' = TRUE
    /\ UNCHANGED <<seen, safe, lost, gain, heldout, hasPower, changed>>

Next == \/ /\ ~promoted
           /\ \/ \E side \in {"base", "candidate"} : Record(side)
              \/ Change
              \/ Promote
        \/ UNCHANGED vars

CompletePair == promoted => seen = {"base", "candidate"}
Safety == promoted => safe
NoLoss == promoted => ~lost
Benefit == promoted => gain
Independent == promoted => (heldout /\ hasPower)
Bound == promoted => ~changed
=============================================================================
