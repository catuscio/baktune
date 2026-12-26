------------------------ MODULE AppLifecycle ------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES owners, state, scope, eligible, presented, reported, lost, pending, writer, resumed
session == <<owners, state, scope, eligible, presented, reported, lost>>
vars == <<session, pending, writer, resumed>>
Init == /\ owners = 0 /\ state = "closed" /\ scope = "none"
        /\ eligible = FALSE /\ presented = FALSE /\ reported = FALSE /\ lost = FALSE
        /\ pending = "none" /\ writer = "none" /\ resumed = "none"

Claim == /\ owners = 0
         /\ owners' = 1 /\ state' = "setup"
         /\ UNCHANGED <<scope, eligible, presented, reported, lost, pending, writer>>
Duplicate == /\ owners = 1 /\ owners' = IF Omit = "Exclusive" THEN 2 ELSE 1
             /\ UNCHANGED <<state, scope, eligible, presented, reported, lost, pending, writer>>
\* A signed updater may mount the next inode at the same path. Only one
\* visible host has authority. Neither host can accept a handoff mid-swap.
\* Entering home parks an editor only after its choice and draft are durable.
Park == /\ state \in {"editing","library"} /\ pending = "none"
        /\ state' = "saved"
        /\ UNCHANGED <<owners,scope,eligible,presented,reported,lost,pending,writer>>
Resume == /\ state = "saved" /\ pending = "none"
          /\ state' = "editing"
          /\ UNCHANGED <<owners,scope,eligible,presented,reported,lost,pending,writer>>
Stage == /\ state \in {"setup","saved"} /\ pending = "none"
         /\ pending' \in {"same", "other"}
         /\ pending' = "same" \/ Omit = "SameInstallation"
         /\ UNCHANGED <<session, writer>>
Settle == /\ pending # "none" /\ pending' = "none"
          /\ UNCHANGED <<session, writer>>
\* A draft has a private pipe, but is never a setup/installation authority.
Configure == /\ state \in {"setup","saved"} /\ pending = "none"
             /\ writer' \in {"setup", "draft"}
             /\ writer' = "setup" \/ Omit = "DraftIsolation"
             /\ UNCHANGED <<session, pending>>
Handoff == /\ owners = 1 /\ state # "loading"
           /\ pending = "none" \/ Omit = "UpdateQuiescence"
           /\ state \in {"setup","library"} \/ Omit = "Idle"
           /\ \E target \in {"A","B"}, valid \in BOOLEAN :
                /\ valid \/ Omit = "Pairing"
                /\ scope' = target /\ eligible' = valid
           /\ lost' = (state = "editing")
           /\ state' = "loading" /\ presented' = FALSE /\ reported' = FALSE
           /\ UNCHANGED <<owners, pending, writer>>
Mounted == /\ state = "loading" /\ presented' = TRUE /\ state' = "library"
           /\ UNCHANGED <<owners,scope,eligible,reported,lost,pending,writer>>
Acknowledge == /\ scope # "none" /\ (presented \/ Omit = "Readiness")
               /\ reported' = TRUE
               /\ UNCHANGED <<owners,state,scope,eligible,presented,lost,pending,writer>>
Toggle == /\ state \in {"library","editing"}
          /\ state' = IF state = "editing" THEN "library" ELSE "editing"
          /\ UNCHANGED <<owners,scope,eligible,presented,reported,lost,pending,writer>>
Quit == /\ state # "editing" /\ pending = "none"
        /\ owners' = 0 /\ state' = "closed" /\ scope' = "none"
        /\ eligible' = FALSE /\ presented' = FALSE /\ reported' = FALSE /\ lost' = FALSE
        /\ UNCHANGED <<pending,writer>>
Normal == Claim \/ Duplicate \/ Handoff \/ Mounted \/ Acknowledge \/ Toggle \/ Quit
          \/ Stage \/ Settle \/ Configure \/ Park \/ Resume
\* Recent history may be reordered or missing after the update. A missing
\* match can settle without reopening. Never substitute another project.
Restore == /\ state = "saved" /\ pending = "same"
           /\ resumed' \in {"A","B"}
           /\ resumed' = scope \/ Omit = "SameProject"
           /\ pending' = "none"
           /\ state' = "editing"
           /\ UNCHANGED <<owners,scope,eligible,presented,reported,lost,writer>>
Next == (Normal /\ resumed' = "none") \/ Restore
Spec == Init /\ [][Next]_vars
Exclusive == owners <= 1
Pairing == scope # "none" => eligible
Readiness == reported => presented
Idle == ~lost
SameInstallation == pending # "other"
UpdateQuiescence == pending # "none" => state \in {"setup","saved"}
DraftIsolation == writer # "draft"
SameProject == resumed # "none" => resumed = scope
=====================================================================
