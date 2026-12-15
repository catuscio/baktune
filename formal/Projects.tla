------------------------- MODULE Projects -------------------------
EXTENDS Naturals
CONSTANTS CheckDigest, CheckCancel, CheckSource
Clients == {1, 2}
VARIABLES cache, owner, waiting, cancelled, changed, bad
vars == <<cache, owner, waiting, cancelled, changed, bad>>
Init == /\ cache = "empty" /\ owner = 0 /\ waiting = {}
        /\ cancelled = {} /\ changed = FALSE /\ bad = "ok"
Queue(c) ==
  /\ c # owner /\ c \notin waiting
  /\ waiting' = waiting \cup {c}
  /\ cancelled' = cancelled \ {c}
  /\ UNCHANGED <<cache,owner,changed,bad>>
Take(c) ==
  /\ owner = 0 /\ c \in waiting /\ c \notin cancelled
  /\ waiting' = waiting \ {c}
  /\ LET hit == cache = "valid" \/ (~CheckDigest /\ cache = "damaged") IN
       /\ owner' = IF hit THEN 0 ELSE c
       /\ bad' = IF hit /\ cache # "valid" THEN "invalid hit" ELSE bad
  /\ changed' = FALSE /\ UNCHANGED <<cache,cancelled>>
Cancel(c) ==
  /\ c \in waiting \cup {owner}
  /\ cancelled' = cancelled \cup {c} /\ waiting' = waiting \ {c}
  /\ UNCHANGED <<cache,owner,changed,bad>>
Finish ==
  /\ owner # 0
  /\ LET publish == (~CheckCancel \/ owner \notin cancelled)
                     /\ (~CheckSource \/ ~changed) IN
      /\ cache' = IF publish THEN "valid" ELSE cache
      /\ bad' = IF publish /\ changed THEN "changed source"
                ELSE IF publish /\ owner \in cancelled THEN "cancelled write" ELSE bad
  /\ owner' = 0 /\ UNCHANGED <<waiting,cancelled,changed>>
Crash == /\ owner' = 0 /\ UNCHANGED <<cache,waiting,cancelled,changed,bad>>
Change == /\ changed' = TRUE /\ UNCHANGED <<owner,cache,waiting,cancelled,bad>>
Damage == /\ owner = 0 /\ cache = "valid" /\ cache' \in {"empty","damaged"}
          /\ UNCHANGED <<owner,waiting,cancelled,changed,bad>>
Next == Finish \/ Crash \/ Change \/ Damage \/
        (\E c \in Clients : Queue(c) \/ Take(c) \/ Cancel(c))
Safety == /\ bad = "ok" /\ owner \notin waiting
          /\ waiting \cap cancelled = {}
          /\ (owner # 0 => cache # "valid")
===================================================================
