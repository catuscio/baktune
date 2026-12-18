------------------------ MODULE AppLifecycle ------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES owners, state, scope, eligible, presented, reported, lost
vars == <<owners, state, scope, eligible, presented, reported, lost>>
Init == /\ owners = 0 /\ state = "closed" /\ scope = "none"
        /\ eligible = FALSE /\ presented = FALSE /\ reported = FALSE /\ lost = FALSE

Claim == /\ owners = 0
         /\ owners' = 1 /\ state' = "setup"
         /\ UNCHANGED <<scope, eligible, presented, reported, lost>>
Duplicate == /\ owners = 1 /\ owners' = IF Omit = "Exclusive" THEN 2 ELSE 1
             /\ UNCHANGED <<state, scope, eligible, presented, reported, lost>>
Handoff == /\ owners = 1 /\ state # "loading"
           /\ state \in {"setup","library"} \/ Omit = "Idle"
           /\ \E target \in {"A","B"}, valid \in BOOLEAN :
                /\ valid \/ Omit = "Pairing"
                /\ scope' = target /\ eligible' = valid
           /\ lost' = (state = "editing")
           /\ state' = "loading" /\ presented' = FALSE /\ reported' = FALSE
           /\ UNCHANGED owners
Mounted == /\ state = "loading" /\ presented' = TRUE /\ state' = "library"
           /\ UNCHANGED <<owners,scope,eligible,reported,lost>>
Acknowledge == /\ scope # "none" /\ (presented \/ Omit = "Readiness")
               /\ reported' = TRUE
               /\ UNCHANGED <<owners,state,scope,eligible,presented,lost>>
Toggle == /\ state \in {"library","editing"}
          /\ state' = IF state = "editing" THEN "library" ELSE "editing"
          /\ UNCHANGED <<owners,scope,eligible,presented,reported,lost>>
Quit == /\ state # "editing" /\ owners' = 0 /\ state' = "closed" /\ scope' = "none"
        /\ eligible' = FALSE /\ presented' = FALSE /\ reported' = FALSE /\ lost' = FALSE
Next == Claim \/ Duplicate \/ Handoff \/ Mounted \/ Acknowledge \/ Toggle \/ Quit
Spec == Init /\ [][Next]_vars
Exclusive == owners <= 1
Pairing == scope # "none" => eligible
Readiness == reported => presented
Idle == ~lost
=====================================================================
