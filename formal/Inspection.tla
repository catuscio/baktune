--------------------------- MODULE Inspection ------------------------------
EXTENDS Naturals
\* A compact observation report belongs to a single model turn. A valid
\* comparison needs both endpoints in that turn, even after paging or error.
CONSTANTS ResetOnStart, RequireBoth, OnlySuccessful, BindReceipt
VARIABLES turn, visible, returned, drift, decision
vars == <<turn, visible, returned, drift, decision>>
Facts == {"onset", "cue"}
Init == /\ turn = 1 /\ visible = {} /\ returned = {}
        /\ drift = FALSE /\ decision = "open"

Read(item, ok) ==
    /\ decision = "open"
    /\ visible' = IF ok \/ ~OnlySuccessful THEN visible \cup {item} ELSE visible
    /\ returned' = IF ok THEN returned \cup {item} ELSE returned
    /\ UNCHANGED <<turn, drift, decision>>

Replace ==
    /\ decision = "open" /\ ~drift /\ drift' = TRUE
    /\ UNCHANGED <<turn, visible, returned, decision>>

Finish ==
    /\ decision = "open"
    /\ decision' = IF (IF RequireBoth THEN Facts \subseteq visible ELSE visible # {})
                       /\ (~BindReceipt \/ ~drift) THEN "credited" ELSE "miss"
    /\ UNCHANGED <<turn, visible, returned, drift>>

Start ==
    /\ decision # "open" /\ turn = 1 /\ turn' = 2
    /\ returned' = {}
    /\ visible' = IF ResetOnStart THEN {} ELSE visible
    /\ decision' = "open" /\ drift' = FALSE

Next == \/ \E item \in Facts, ok \in BOOLEAN : Read(item, ok)
        \/ Replace \/ Finish \/ Start
        \/ /\ turn = 2 /\ decision # "open" /\ UNCHANGED vars
Supported == decision = "credited" => (Facts \subseteq returned /\ ~drift)
=============================================================================
