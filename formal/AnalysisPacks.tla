---- MODULE AnalysisPacks ----
CONSTANT Omit
VARIABLES files, enabled, request, revoked
vars == <<files, enabled, request, revoked>>
Models == {"small","full","guitar"}
Beats == {"small","full"}
All == Models \cup {"runtime"}
Init == /\ files = {}
        /\ enabled = {}
        /\ request = {}
        /\ revoked = FALSE
Uninstall == /\ revoked' = TRUE
             /\ enabled' = IF Omit = "Reconsent" THEN enabled ELSE {}
             /\ UNCHANGED files
Install(k) == /\ files' = files \cup {k}
              /\ UNCHANGED enabled
Remove(k) == /\ files' = files \ {k}
             /\ enabled' = IF k = "runtime" THEN {} ELSE enabled \ {k}
Enable(k) == /\ {k, "runtime"} \subseteq files
             /\ enabled' = IF k \in Beats /\ Omit # "Exclusive"
                           THEN (enabled \ Beats) \cup {k} ELSE enabled \cup {k}
             /\ UNCHANGED files
\* Missing or corrupt bytes leave the user's preference but block dispatch.
Invalidate(k) == /\ files' = files \ {k}
                 /\ UNCHANGED enabled
Dispatch(k) == /\ k \in enabled \/ Omit = "Consent"
               /\ {k,"runtime"} \subseteq files \/ Omit = "Integrity"
               /\ request' = {k}
               /\ UNCHANGED <<files, enabled>>
Next == \/ /\ request' = {}
           /\ \/ Uninstall
              \/ /\ UNCHANGED revoked
                 /\ \E k \in All : Install(k) \/ Remove(k) \/ Invalidate(k)
              \/ /\ revoked' = FALSE
                 /\ \E k \in Models : Enable(k)
        \/ /\ UNCHANGED revoked
           /\ \E k \in Models : Dispatch(k)
Reconsent == revoked => enabled = {}
Exclusive == ~ (Beats \subseteq enabled)
Consent == request \subseteq enabled
Integrity == request = {} \/ (request \cup {"runtime"}) \subseteq files
====
