------------------------- MODULE Persistence -------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES head, receipt, history, phase, reviewed, intact, restored
vars == <<head,receipt,history,phase,reviewed,intact,restored>>
Init == /\ head = 1 /\ receipt = 1 /\ history = 1 /\ phase = "old"
        /\ reviewed = 0 /\ intact = TRUE /\ restored = 0
Step(p) == /\ phase' = p /\ UNCHANGED <<head,receipt,history,reviewed,intact,restored>>
Next == \/ /\ phase = "old" /\ phase' = "staged" /\ history' = 2
           /\ UNCHANGED <<head,receipt,reviewed,intact,restored>>
        \/ /\ phase = "staged" /\ phase' = "invalidate"
           /\ receipt' = IF Omit = "Fresh" THEN receipt ELSE 0
           /\ UNCHANGED <<head,history,reviewed,intact,restored>>
        \/ /\ phase = "invalidate" /\ phase' = "published" /\ head' = 2
           /\ UNCHANGED <<receipt,history,reviewed,intact,restored>>
        \/ /\ phase = "published" /\ phase' = "done" /\ receipt' = head
           /\ UNCHANGED <<head,history,reviewed,intact,restored>>
        \/ /\ phase \in {"old","staged","invalidate","published","done"}
           /\ Step("damaged")
        \/ /\ phase = "damaged" /\ receipt # 0 /\ reviewed' = receipt
           /\ phase' = "offered" /\ intact' \in BOOLEAN
           /\ UNCHANGED <<head,receipt,history,restored>>
        \/ /\ phase = "offered" \/ (Omit = "Consent" /\ phase = "damaged" /\ receipt # 0)
           /\ (intact \/ Omit = "Recheck")
           /\ restored' = IF Omit = "Published" THEN history ELSE receipt
           /\ phase' = "restored"
           /\ UNCHANGED <<head,receipt,history,reviewed,intact>>
        \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars
Fresh == receipt # 0 => receipt = head
Published == restored # 0 => restored = head
Consent == restored # 0 => reviewed # 0
Recheck == restored # 0 => intact
=======================================================================
