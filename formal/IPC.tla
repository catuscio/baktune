------------------------------- MODULE IPC -------------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES peer, scope, sent, generation, consumed, identified
vars == <<peer,scope,sent,generation,consumed,identified>>
Init == /\ peer \in BOOLEAN /\ scope \in BOOLEAN /\ sent = 0
        /\ generation = 1 /\ consumed = FALSE /\ identified = FALSE
Next == /\ UNCHANGED <<peer,scope>>
        /\ \/ /\ sent = 0 /\ (peer \/ Omit = "Peer")
              /\ (scope \/ Omit = "Scoped")
              /\ sent' = generation /\ UNCHANGED <<generation,consumed,identified>>
           \/ /\ ~consumed /\ generation = 1 /\ generation' = 2
              /\ UNCHANGED <<sent,consumed,identified>>
           \/ /\ ~consumed /\ sent > 0 /\ (sent = generation \/ Omit = "Current")
              /\ identified' = TRUE \/ (Omit = "Matched" /\ identified' = FALSE)
              /\ consumed' = TRUE /\ UNCHANGED <<sent,generation>>
           \/ UNCHANGED <<sent,generation,consumed,identified>>
Spec == Init /\ [][Next]_vars
Peer == sent # 0 => peer
Scoped == sent # 0 => scope
Current == consumed => sent = generation
Matched == consumed => identified
===========================================================================
