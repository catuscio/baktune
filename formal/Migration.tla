--------------------------- MODULE Migration ---------------------------
CONSTANT Omit
VARIABLES phase, active, valid, linked, clients, scope, retired
vars == <<phase,active,valid,linked,clients,scope,retired>>
Init == /\ phase = "preflight" /\ active = "old" /\ valid \in BOOLEAN
        /\ linked \in BOOLEAN /\ clients = "existing" /\ scope = "existing"
        /\ retired = FALSE
Next == /\ UNCHANGED <<valid,linked>>
        /\ \/ /\ phase = "preflight" /\ (~linked \/ Omit = "Local")
              /\ phase' = "staged" /\ retired' = (Omit = "Retain")
              /\ UNCHANGED <<active,clients,scope>>
           \/ /\ phase = "staged" /\ (valid \/ Omit = "Validated")
              /\ phase' = "committed" /\ active' = "new"
              /\ clients' = IF Omit = "Profiles" THEN "replaced" ELSE clients
              /\ scope' = IF Omit = "Scope" THEN "other" ELSE scope
              /\ UNCHANGED retired
           \/ /\ phase = "committed" /\ retired' = TRUE
              /\ UNCHANGED <<active,clients,scope,phase>>
           \/ UNCHANGED <<active,clients,scope,phase,retired>>
Spec == Init /\ [][Next]_vars
Local == linked => active = "old"
Retain == retired => active = "new"
Validated == active = "new" => valid
Profiles == clients = "existing"
Scope == scope = "existing"
========================================================================
