--------------------------- MODULE LaunchFrame ---------------------------
EXTENDS Naturals
CONSTANT Omit
VARIABLES trusted, size, valid, reading, received, eof, dispatched
vars == <<trusted, size, valid, reading, received, eof, dispatched>>

\* Two units represent the largest permitted body. A peer can stop after
\* any fragment or keep the stream open while waiting for its status byte.
Init == /\ trusted \in BOOLEAN /\ valid \in BOOLEAN /\ size \in 0..3
        /\ reading = FALSE /\ received = 0 /\ eof = FALSE /\ dispatched = FALSE
Header == /\ ~reading /\ (trusted \/ Omit = "Authenticated")
          /\ (size \in 1..2 \/ Omit = "Bounded")
          /\ reading' = TRUE
          /\ UNCHANGED <<trusted, size, valid, received, eof, dispatched>>
Fragment == /\ reading /\ ~eof /\ ~dispatched /\ received < size
            /\ received' = received + 1
            /\ UNCHANGED <<trusted, size, valid, reading, eof, dispatched>>
Close == /\ reading /\ ~eof /\ eof' = TRUE
         /\ UNCHANGED <<trusted, size, valid, reading, received, dispatched>>
Deliver == /\ reading /\ ~dispatched
           /\ (received = size \/ Omit = "Complete")
           /\ (valid \/ Omit = "Parsed")
           /\ (eof \/ Omit # "NoEndWait")
           /\ dispatched' = TRUE
           /\ UNCHANGED <<trusted, size, valid, reading, received, eof>>
Next == Header \/ Fragment \/ Close \/ Deliver \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars
Authenticated == reading => trusted
Bounded == reading => size \in 1..2
Complete == dispatched => received = size
Parsed == dispatched => valid
NoEndWait == (reading /\ valid /\ received = size /\ ~dispatched)
             => ENABLED Deliver
=============================================================================
