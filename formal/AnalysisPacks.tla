---- MODULE AnalysisPacks ----
CONSTANT Omit
VARIABLES files, enabled, request, revoked, downloaded, granted, restored
vars == <<files, enabled, request, revoked, downloaded, granted, restored>>
Models == {"small","full","ensemble","guitar","bass","drums"}
Beats == {"small","full","ensemble"}
All == {"runtime","small","full","guitar","drums"}
Required(k) == {"runtime"} \cup
               (CASE k = "ensemble" -> {"small","full"}
                  [] k = "bass" -> {"guitar"}
                  [] OTHER -> {k})
Init == /\ files = {}
        /\ enabled = {}
        /\ granted = {}
        /\ request = {}
        /\ downloaded = {}
        /\ restored = {}
        /\ revoked = FALSE
Uninstall == /\ revoked' = TRUE
             /\ enabled' = IF Omit = "Reconsent" THEN enabled ELSE {}
             /\ granted' = {}
             /\ UNCHANGED files
Install(k) == /\ files' = files \cup {k}
              /\ IF k \in files \/ Omit = "Repair" THEN UNCHANGED <<enabled, granted>>
                 ELSE /\ enabled' = {m \in enabled : k \notin Required(m)}
                      /\ granted' = {m \in granted : k \notin Required(m)}
Remove(k) == /\ files' = files \ {k}
             /\ enabled' = {m \in enabled : k \notin Required(m)}
             /\ granted' = {m \in granted : k \notin Required(m)}
Enable(k) == /\ Required(k) \subseteq files
             /\ LET next == IF k \in Beats /\ Omit # "Exclusive"
                            THEN (enabled \ Beats) \cup {k} ELSE enabled \cup {k}
                IN /\ granted' = next
                   /\ enabled' = IF k = "guitar" /\ Omit = "Purpose"
                                 THEN next \cup {"bass"} ELSE next
             /\ UNCHANGED files
\* Missing or corrupt bytes leave the user's preference but block dispatch.
Invalidate(k) == /\ files' = files \ {k}
                 /\ UNCHANGED <<enabled, granted>>
Dispatch(k) == /\ k \in enabled \/ Omit = "Consent"
               /\ Required(k) \subseteq files \/ Omit = "Integrity"
               /\ request' = {k}
               /\ UNCHANGED <<files, enabled, granted>>
Disable(k) == /\ enabled' = enabled \ {k}
              /\ granted' = granted \ {k}
              /\ UNCHANGED files
Download(k) == /\ k # "drums" \/ Omit = "ImportOnly"
               /\ downloaded' = {k}
               /\ Install(k)
Local ==
        \/ /\ request' = {}
           /\ \/ Uninstall
              \/ /\ UNCHANGED revoked
                 /\ \/ \E k \in All : Install(k) \/ Remove(k) \/ Invalidate(k)
                    \/ \E k \in Models : Disable(k)
              \/ /\ revoked' = FALSE
                 /\ \E k \in Models : Enable(k)
        \/ /\ UNCHANGED revoked
           /\ \E k \in Models : Dispatch(k)
Step == \/ /\ downloaded' = {}
           /\ Local
        \/ /\ request' = {}
           /\ UNCHANGED revoked
           /\ \E k \in All : Download(k)
Next == /\ Step
        /\ restored' = files' \ files
Repair == \A k \in enabled : Required(k) \cap restored = {}
ImportOnly == "drums" \notin downloaded
Reconsent == revoked => enabled = {}
Exclusive == \A a,b \in (Beats \cap enabled) : a = b
Consent == request \subseteq enabled
Integrity == \A k \in request : Required(k) \subseteq files
Purpose == enabled \subseteq granted
====
