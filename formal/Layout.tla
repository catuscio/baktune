------------------------------ MODULE Layout --------------------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC
\* Three files in arbitrary order. Tags are optional observations shared by
\* multiple files. One selected file can have two independent signal columns.
CONSTANTS SelectedOnly, KeepRepeatedRoles, KeepSides
VARIABLES order, selected, role, width
Files == 1..3
Init == /\ order \in Permutations(Files)
        /\ selected \in (SUBSET Files) \ {{}}
        /\ role \in [Files -> {"named", "unknown"}]
        /\ width \in [Files -> 1..2]
Next == UNCHANGED <<order, selected, role, width>>

Earlier(i) == \E j \in 1..(i-1) :
               order[j] \in selected /\ role[order[j]] = role[order[i]]
Keep(i) == /\ (~SelectedOnly \/ order[i] \in selected)
           /\ (KeepRepeatedRoles \/ ~Earlier(i))
Sides(i) == IF KeepSides THEN width[order[i]] ELSE 1
Columns(i) == IF Keep(i) THEN [s \in 1..Sides(i) |-> <<order[i], s>>] ELSE <<>>
Flat == Columns(1) \o Columns(2) \o Columns(3)

\* Independent check via the set of all selected file-side pairs and the
\* number of selected sides that precede each recording in the chosen order.
Expected == {p \in selected \X (1..2) : p[2] <= width[p[1]]}
Before(i) == {p \in Expected : \E j \in 1..(i-1) : order[j] = p[1]}
Faithful ==
    /\ Len(Flat) = Cardinality(Expected)
    /\ \A i \in Files : order[i] \in selected =>
        \A s \in 1..width[order[i]] :
           LET c == Cardinality(Before(i)) + s
           IN IF c \in DOMAIN Flat THEN Flat[c] = <<order[i],s>> ELSE FALSE
=============================================================================
