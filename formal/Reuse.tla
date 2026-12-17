------------------------------ MODULE Reuse ---------------------------------
EXTENDS Naturals, Sequences, FiniteSets, TLC
\* Abstract a rendered edit map by its ordered, unmixed source spans.
\* Each span is half open. One varying pair is enough to witness reuse.
CONSTANTS SortBySource, RetainFarthest, RequireChange
VARIABLES spans, change
Segments == {p \in (0..5) \X (0..5) : p[1] <= p[2]}
Init == /\ spans \in [1..3 -> Segments]
        /\ change \in 0..4  \* 4 represents constant audio.
Next == UNCHANGED <<spans, change>>

\* Independent oracle. Count different spans containing both samples.
Copies == {i \in 1..3 : spans[i][1] <= change /\ change + 1 < spans[i][2]}

Earlier(a,b) == a[1] < b[1] \/ (a[1] = b[1] /\ a[2] < b[2])
Rows == IF SortBySource THEN SortSeq(spans, Earlier) ELSE spans
Max(a,b) == IF a > b THEN a ELSE b
Through(i) == IF i = 2 \/ ~RetainFarthest THEN Rows[i-1][2]
              ELSE Max(Rows[1][2], Rows[2][2])
Cue == \E i \in 2..3 :
           LET first == Rows[i][1]
               last == IF Through(i) < Rows[i][2] THEN Through(i) ELSE Rows[i][2]
           IN /\ first + 1 < last
              /\ (~RequireChange \/ (first <= change /\ change + 1 < last))
Exact == Cue = (Cardinality(Copies) >= 2)
=============================================================================
