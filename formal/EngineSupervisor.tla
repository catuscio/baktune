------------------------- MODULE EngineSupervisor --------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES state, readOnly, prior, faults, sends, replies, detached
vars == <<state, readOnly, prior, faults, sends, replies, detached>>
Init == /\ state = "pending" /\ readOnly \in BOOLEAN /\ detached = {}
        /\ prior \in 0..3 /\ faults = 0 /\ sends = 0 /\ replies = 0
Terminal == state \in {"done", "failed", "cooldown"}
Step(s) == /\ state' = s /\ UNCHANGED <<faults, sends, replies>>
Live == /\ UNCHANGED <<readOnly, prior, detached>>
        /\ \/ /\ state = "pending"
              /\ IF prior + faults >= 3 /\ Omit # "Circuit"
                 THEN Step("cooldown") ELSE Step("starting")
           \/ /\ state = "starting" /\ Step("failed")
           \/ /\ state = "starting" /\ state' = "sent"
              /\ sends' = sends + 1 /\ UNCHANGED <<faults, replies>>
           \/ /\ state = "sent" /\ Step("failed")  \* timeout
           \/ /\ state = "sent" /\ faults' = faults + 1
              /\ UNCHANGED <<sends, replies>>
              /\ state' = IF (readOnly \/ Omit = "NoReplay")
                             /\ (sends < 2 \/ Omit = "Bounded")
                           THEN "pending" ELSE "failed"
           \/ /\ state = "sent" /\ replies' \in 0..sends
              /\ UNCHANGED <<sends, faults>>
              /\ state' = IF replies' = sends \/ Omit = "Correlated"
                           THEN "done" ELSE "failed"
           \/ /\ Terminal /\ UNCHANGED vars
\* Force Quit skips the host's normal cleanup. A worker can already have
\* launched an analyzer that does not read the host's pipes.
HostExit == /\ state \in {"starting", "sent"}
            /\ Step("detached") /\ UNCHANGED <<readOnly, prior>>
            /\ detached' \in IF state = "starting" THEN {{"engine"}}
                            ELSE {{"engine"}, {"engine", "analyzer"}}
Reap == /\ state = "detached" /\ Step("failed") /\ UNCHANGED <<readOnly, prior>>
        /\ detached' = IF Omit = "NoOrphans" THEN detached \ {"engine"} ELSE {}
Next == Live \/ HostExit \/ Reap
NoOrphans == Terminal => detached = {}
NoReplay == ~readOnly => sends <= 1
Correlated == state = "done" => replies = sends
Bounded == sends <= 2
Circuit == state = "starting" => prior + faults < 3
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Settles == <>Terminal
============================================================================
