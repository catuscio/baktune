----------------------------- MODULE Update -----------------------------
EXTENDS TLC
CONSTANT Omit
VARIABLES phase, consent, signed, newer, backup, app, ready, plugin
vars == <<phase, consent, signed, newer, backup, app, ready, plugin>>
Init == /\ phase = "offer" /\ app = "old" /\ plugin = "old"
        /\ consent \in BOOLEAN /\ signed \in BOOLEAN /\ newer \in BOOLEAN
        /\ backup = FALSE /\ ready = FALSE
Terminal == phase \in {"done","aborted","recover","interrupted"}
Step(p) == /\ phase' = p /\ UNCHANGED <<backup, app, ready, plugin>>
Allow(flag, guard) == flag \/ Omit = guard
Next == /\ UNCHANGED <<consent, signed, newer>>
        /\ \/ /\ phase = "offer"
              /\ IF Allow(consent,"Consent") /\ Allow(newer,"Version")
                 THEN Step("download") ELSE Step("aborted")
           \/ /\ phase = "download"
              /\ IF Allow(signed,"Signature") THEN Step("extract") ELSE Step("aborted")
           \/ /\ phase = "extract"
              /\ phase' = "boot" /\ app' = "new" /\ backup' = TRUE
              /\ UNCHANGED <<ready, plugin>>
           \/ /\ phase \in {"offer","download","extract"} /\ Step("aborted")
           \/ /\ phase = "boot" /\ phase' = "setup"
              /\ ready' = TRUE /\ UNCHANGED <<backup, app, plugin>>
           \/ /\ phase \in {"boot","setup"} /\ Step("rollback")
           \/ /\ phase = "rollback"
              /\ \/ /\ phase' = "aborted" /\ app' = "old" /\ backup' = FALSE
                    /\ UNCHANGED <<ready, plugin>>
                 \/ /\ phase' = "recover" /\ backup' = (Omit # "Backup")
                    /\ UNCHANGED <<ready, app, plugin>>
           \/ /\ phase = "setup" \/ (phase = "boot" /\ Omit = "Ready")
              /\ phase' = "committed" /\ plugin' = "new"
              /\ UNCHANGED <<ready, app, backup>>
           \/ /\ phase = "committed" /\ phase' = "done" /\ backup' = FALSE
              /\ UNCHANGED <<ready, app, plugin>>
           \/ /\ ~Terminal /\ Step("interrupted")
           \/ /\ Terminal /\ UNCHANGED vars
Consent == phase \in {"download","extract"} \/ app = "new" => consent
Version == app = "new" => newer
Signature == phase = "extract" \/ app = "new" => signed
Backup == app = "new" /\ plugin = "old" => backup
Ready == plugin = "new" => ready /\ app = "new"
Outcome == /\ (phase = "aborted" => app = "old" /\ plugin = "old")
           /\ (phase = "done" => app = "new" /\ plugin = "new")
Spec == Init /\ [][Next]_vars /\ WF_vars(Next)
Settles == <>Terminal
=========================================================================
