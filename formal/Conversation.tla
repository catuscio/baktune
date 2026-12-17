--------------------------- MODULE Conversation ---------------------------
EXTENDS Naturals
CONSTANT Omit
Guard(name, predicate) == Omit = name \/ predicate

\* One scoped connection. A second client can send a message, even for the
\* same song. A new folder, disconnect, or fresh share invalidates the token.
VARIABLES selected, epoch, shared, pending, follow, view, playing, bad
vars == <<selected, epoch, shared, pending, follow, view, playing, bad>>
Init == /\ selected = FALSE /\ epoch = 0 /\ shared = FALSE /\ pending = 0
        /\ follow = TRUE /\ view = "idle" /\ playing = FALSE /\ bad = "none"

Pick(confirmed) ==
    /\ epoch < 3 /\ Guard("picker", confirmed)
    /\ selected' = TRUE /\ epoch' = epoch + 1 /\ shared' = FALSE
    /\ bad' = IF confirmed THEN bad ELSE "no selection"
    /\ UNCHANGED <<pending, follow, view, playing>>

\* Closing access must also revoke work staged before the change.
Disconnect ==
    /\ selected /\ epoch < 3
    /\ selected' = FALSE /\ shared' = FALSE /\ epoch' = epoch + 1
    /\ UNCHANGED <<pending, follow, view, playing, bad>>

Publish(consent) ==
    /\ selected /\ epoch < 3 /\ Guard("share", consent)
    /\ epoch' = epoch + 1 /\ shared' = TRUE
    /\ bad' = IF consent THEN bad ELSE "no consent"
    /\ UNCHANGED <<selected, pending, follow, view, playing>>

Stage(sameClient) ==
    /\ selected /\ shared /\ Guard("client", sameClient)
    /\ pending' = epoch
    /\ bad' = IF sameClient THEN bad ELSE "foreign reply"
    /\ UNCHANGED <<selected, epoch, shared, follow, view, playing>>

\* The player checks the binding again when staging finishes. Both automatic
\* follow and an explicit preview must leave a running take alone.
Display(automatic) ==
    /\ pending # 0
    /\ Guard("binding", selected /\ shared /\ pending = epoch)
    /\ Guard("playback", ~playing)
    /\ Guard("follow", ~automatic \/ (follow /\ view = "idle"))
    /\ view' = "preview" /\ pending' = 0
    /\ bad' = IF pending # epoch \/ ~shared \/ ~selected THEN "expired"
              ELSE IF playing THEN "interrupted"
              ELSE IF automatic /\ (~follow \/ view # "idle") THEN "focus"
              ELSE bad
    /\ UNCHANGED <<selected, epoch, shared, follow, playing>>

Decide(musician) ==
    /\ view = "preview" /\ Guard("authority", musician)
    /\ view' = "chosen"
    /\ bad' = IF musician THEN bad ELSE "agent approval"
    /\ UNCHANGED <<selected, epoch, shared, pending, follow, playing>>

Interact ==
    /\ UNCHANGED <<selected, epoch, shared, pending, bad>>
    /\ \/ /\ follow' = ~follow /\ UNCHANGED <<view, playing>>
       \/ /\ view \in {"preview","chosen"} /\ playing' = ~playing
          /\ UNCHANGED <<view, follow>>
       \/ /\ ~playing /\ view' \in {"idle","draft"}
          /\ UNCHANGED <<playing, follow>>

Next == \/ Disconnect \/ Interact
        \/ \E b \in BOOLEAN : Pick(b) \/ Publish(b) \/ Stage(b) \/ Display(b) \/ Decide(b)
Authorized == bad \notin {"no selection","no consent","foreign reply"} /\ (shared => selected)
Fresh == bad # "expired"
Uninterrupted == bad # "interrupted"
Focus == bad # "focus"
Musician == bad # "agent approval"
=============================================================================
