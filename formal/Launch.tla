------------------------------ MODULE Launch ------------------------------
EXTENDS Naturals
CONSTANT Omit
Guard(name, predicate) == Omit = name \/ predicate

\* A second connection to A still uses a different installed runtime.
Scope(epoch) == IF epoch = 2 THEN "demo" ELSE "A"
VARIABLES active, pending, ready, bad
vars == <<active, pending, ready, bad>>
Init == active = 1 /\ pending = 0 /\ ready = 0 /\ bad = "none"

Reconnect ==
    /\ active < 3 /\ active' = active + 1 /\ ready' = 0
    /\ UNCHANGED <<pending, bad>>

\* Model direct launches and the explicit agent invocation separately.
Open(player, runtime, scope) ==
    /\ pending = 0 /\ runtime <= active
    /\ Guard("agent", player)
    /\ Guard("runtime", runtime = active)
    /\ Guard("folder", scope = Scope(active))
    /\ pending' = runtime
    /\ bad' = IF ~player THEN "direct player"
              ELSE IF runtime # active THEN "wrong runtime"
              ELSE IF scope # Scope(active) THEN "wrong song" ELSE bad
    /\ UNCHANGED <<active, ready>>

\* The setup lock serializes this final comparison with activation.
Return ==
    /\ pending # 0 /\ pending' = 0
    /\ ready' = IF Guard("recheck", pending = active) THEN pending ELSE ready
    /\ UNCHANGED <<active, bad>>

Next == \/ Reconnect \/ Return
        \/ \E player \in BOOLEAN, r \in 1..3, s \in {"A","demo"} : Open(player,r,s)
        \/ UNCHANGED vars

Authorized == bad = "none"
Current == ready = 0 \/ ready = active
Available == pending = 0 => ENABLED Open(TRUE, active, Scope(active))
=============================================================================
