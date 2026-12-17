--------------------------- MODULE Performance ---------------------------
EXTENDS Naturals, Sequences
CONSTANT Omit
Guard(name, predicate) == Omit = name \/ predicate

\* One song, two simultaneous captures, an independent double (3) and a
\* reference (4). The musician supplies this partition and the file order.
Instruments == {"drums", "guitar", "bass"}
Groups == {<<1>>, <<2>>, <<1,2>>, <<2,1>>}
Attempts == Groups \cup {<<1,3>>, <<4,1>>, <<1,1>>}
Verdicts == {"pass", "fail", "unknown"}
Variants == {"original", "edit"}
Original == [source |-> 1, preview |-> 1, dry |-> 1, editMap |-> 1]
Proofs == {Original, [Original EXCEPT !.source = 2], [Original EXCEPT !.preview = 2],
           [Original EXCEPT !.dry = 2], [Original EXCEPT !.editMap = 2]}

VARIABLES phase, instrument, targets, consent, shared, checks, vote, revisit, release
vars == <<phase, instrument, targets, consent, shared, checks, vote, revisit, release>>
Init ==
    /\ phase = "pick" /\ instrument \in Instruments
    /\ targets = <<>> /\ consent = FALSE /\ shared = {}
    /\ checks = [hard |-> "pending", ear |-> "pending"]
    /\ vote = [who |-> "none", take |-> "none", proof |-> Original]
    /\ revisit = FALSE /\ release = {}

Open(t, confirmed) ==
    /\ phase = "pick"
    /\ Guard("membership", (\A i \in DOMAIN t : t[i] \in {1,2}) /\
                           (\A i,j \in DOMAIN t : t[i] = t[j] => i = j))
    /\ Guard("consent", Len(t) = 1 \/ confirmed)
    /\ phase' = "open" /\ targets' = t /\ consent' = confirmed
    /\ UNCHANGED <<instrument, shared, checks, vote, revisit, release>>

\* One optional share. Exercise stale requests independently; a reordered
\* group is a different request even if the selected IDs form the same set.
Current == [folder |-> 1, id |-> 1, revision |-> 2, part |-> instrument, files |-> targets]
Requests ==
    {Current, [Current EXCEPT !.folder = 2], [Current EXCEPT !.id = 2],
     [Current EXCEPT !.revision = 1], [Current EXCEPT !.files = <<1,3>>],
     [Current EXCEPT !.files = <<2,1>>]}
    \cup {[Current EXCEPT !.part = p] : p \in Instruments}
Share(r) ==
    /\ phase = "open" /\ shared = {}
    /\ Guard("folder", r.folder = Current.folder)
    /\ Guard("project", r.id = Current.id)
    /\ Guard("revision", r.revision = Current.revision)
    /\ Guard("instrument", r.part = instrument)
    /\ Guard("targets", r.files = targets)
    /\ shared' = {r}
    /\ UNCHANGED <<phase, instrument, targets, consent, checks, vote, revisit, release>>

Preview ==
    /\ phase = "open" /\ phase' = "listen"
    /\ checks' \in [hard: Verdicts, ear: {"clear", "review", "unknown"}]
    /\ UNCHANGED <<instrument, targets, consent, shared, vote, revisit, release>>
Approve(person, choice, proof) ==
    /\ phase = "listen"
    /\ Guard("musician", person = "musician")
    /\ Guard("preview", checks.hard = "pass")
    /\ Guard("proof", proof = Original)
    /\ Omit # "allowWarnings" \/ checks.ear = "clear"
    /\ phase' = "chosen" /\ vote' = [who |-> person, take |-> choice, proof |-> proof]
    /\ UNCHANGED <<instrument, targets, consent, shared, checks, revisit, release>>
Flag ==
    /\ phase = "chosen" /\ ~revisit /\ revisit' = TRUE
    /\ UNCHANGED <<phase, instrument, targets, consent, shared, checks, vote, release>>

\* A later decision can pick the very same take. A different revision
\* must still invalidate a release prepared with the old snapshot.
Snapshot == [revision |-> 1, choice |-> vote.take, proof |-> vote.proof]
Snapshots == {[Snapshot EXCEPT !.proof = h] : h \in Proofs}
             \cup {[Snapshot EXCEPT !.revision = 2], [Snapshot EXCEPT !.choice = "other"]}

\* The symbolic map identifies the entire selected sample map on each side.
\* The two recordings have different channel counts and encodings.
Expected ==
    [order |-> targets,
     sides |-> [i \in DOMAIN targets |-> IF targets[i] = 1 THEN 1 ELSE 2],
     encoding |-> [i \in DOMAIN targets |-> IF targets[i] = 1 THEN "pcm24" ELSE "float32"],
     maps |-> [i \in DOMAIN targets |->
                  [s \in 1..(IF targets[i] = 1 THEN 1 ELSE 2) |-> vote.take]]]
Bundles ==
    {Expected, [Expected EXCEPT !.order[1] = 3], [Expected EXCEPT !.order[1] = 4],
     [Expected EXCEPT !.sides[1] = 3 - @],
     [Expected EXCEPT !.encoding[1] = IF @ = "pcm24" THEN "float32" ELSE "pcm24"],
     [Expected EXCEPT !.maps[1][1] = "other"]}
Publish(bundle, approval, verdict) ==
    /\ phase = "chosen"
    /\ Guard("revisit", ~revisit)
    /\ Guard("snapshot", approval = Snapshot)
    /\ Guard("verification", verdict = "pass")
    /\ Guard("order", bundle.order = targets)
    /\ Guard("sides", bundle.sides = Expected.sides)
    /\ Guard("format", bundle.encoding = Expected.encoding)
    /\ Guard("mapping", bundle.maps = Expected.maps)
    /\ phase' = "published"
    /\ release' = {[files |-> bundle, approval |-> approval, verdict |-> verdict]}
    /\ UNCHANGED <<instrument, targets, consent, shared, checks, vote, revisit>>

Next == \/ \E t \in Attempts, c \in BOOLEAN : Open(t,c)
        \/ \E r \in Requests : Share(r)
        \/ Preview
        \/ \E p \in {"musician","agent","automatic"}, k \in Variants, h \in Proofs :
               Approve(p,k,h)
        \/ Flag
        \/ /\ phase = "chosen"
           /\ \E b \in Bundles, a \in Snapshots, v \in Verdicts : Publish(b,a,v)
        \/ UNCHANGED vars

Linked == phase # "pick" => /\ targets \in Groups /\ (Len(targets) = 1 \/ consent)
Scoped == shared \subseteq {Current}
Approved == phase \in {"chosen", "published"} =>
    /\ vote.who = "musician" /\ checks.hard = "pass" /\ vote.proof = Original
Verified == \A r \in release : ~revisit /\ r.verdict = "pass" /\ r.approval = Snapshot
Faithful == \A r \in release : r.files = Expected

\* A safe implementation that blocks every take would be unusable. Check
\* each valid path even with advisory warnings, including keeping the original.
Available ==
    /\ phase = "pick" => \A t \in Groups : ENABLED Open(t,TRUE)
    /\ phase = "open" /\ shared = {} => ENABLED Share(Current)
    /\ phase = "open" => ENABLED Preview
    /\ phase = "listen" /\ checks.hard = "pass" =>
           \A choice \in Variants : ENABLED Approve("musician",choice,Original)
    /\ phase = "chosen" /\ ~revisit => ENABLED Publish(Expected,Snapshot,"pass")
=============================================================================
