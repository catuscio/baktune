--------------------------- MODULE Conversation ---------------------------
EXTENDS Naturals
CONSTANT Omit
Guard(name, predicate) == Omit = name \/ predicate

\* One scoped connection. A second client can send a message, even for the
\* same song. A new folder, disconnect, or fresh share invalidates the token.
VARIABLES selected, epoch, shared, pending, stopped, view, playing, bad
vars == <<selected, epoch, shared, pending, stopped, view, playing, bad>>
Init == /\ selected = FALSE /\ epoch = 0 /\ shared = FALSE /\ pending = 0
        /\ stopped = FALSE /\ view = "idle" /\ playing = FALSE /\ bad = "none"

Pick(confirmed) ==
    /\ epoch < 3 /\ Guard("picker", confirmed)
    /\ selected' = TRUE /\ epoch' = epoch + 1 /\ shared' = FALSE
    /\ bad' = IF confirmed THEN bad ELSE "no selection"
    /\ stopped' = FALSE
    /\ UNCHANGED <<pending, view, playing>>

\* Closing access must also revoke work staged before the change.
Disconnect ==
    /\ selected /\ epoch < 3
    /\ selected' = FALSE /\ shared' = FALSE /\ epoch' = epoch + 1
    /\ UNCHANGED <<pending, stopped, view, playing, bad>>

 \* The connected folder must match a ready saved project. Stopping the
 \* link blocks automatic refresh until the musician reopens the session.
Publish(matches) ==
    /\ selected /\ epoch < 3 /\ Guard("scope", matches)
    /\ Guard("stop", ~stopped)
    /\ epoch' = epoch + 1 /\ shared' = TRUE
    /\ bad' = IF ~matches THEN "other song" ELSE IF stopped THEN "stopped" ELSE bad
    /\ UNCHANGED <<selected, pending, stopped, view, playing>>

Stop ==
    /\ shared /\ ~stopped
    /\ shared' = FALSE /\ stopped' = TRUE
    /\ UNCHANGED <<selected, epoch, pending, view, playing, bad>>

Stage(sameClient) ==
    /\ selected /\ shared /\ Guard("client", sameClient)
    /\ pending' = epoch
    /\ bad' = IF sameClient THEN bad ELSE "foreign reply"
    /\ UNCHANGED <<selected, epoch, shared, stopped, view, playing>>

\* Only the latest bound proposal may replace a paused comparison.
Display ==
    /\ pending # 0
    /\ Guard("binding", selected /\ shared /\ pending = epoch)
    /\ Guard("playback", ~playing)
    /\ Guard("editing", view # "draft")
    /\ view' = "preview" /\ pending' = 0
    /\ bad' = IF pending # epoch \/ ~shared \/ ~selected THEN "expired"
              ELSE IF playing THEN "interrupted"
              ELSE IF view = "draft" THEN "focus"
              ELSE bad
    /\ UNCHANGED <<selected, epoch, shared, stopped, playing>>

Decide(musician) ==
    /\ view = "preview" /\ Guard("authority", musician)
    /\ view' = "chosen"
    /\ bad' = IF musician THEN bad ELSE "agent approval"
    /\ UNCHANGED <<selected, epoch, shared, pending, stopped, playing>>

Interact ==
    /\ UNCHANGED <<selected, epoch, shared, pending, stopped, bad>>
    /\ \/ /\ view \in {"preview","chosen"} /\ playing' = ~playing
          /\ UNCHANGED view
       \/ /\ ~playing /\ view' \in {"idle","draft"}
          /\ UNCHANGED playing

Next == \/ Disconnect \/ Stop \/ Interact \/ Display
        \/ \E b \in BOOLEAN : Pick(b) \/ Publish(b) \/ Stage(b) \/ Decide(b)
Authorized == bad \notin {"no selection","other song","stopped","foreign reply"} /\ (shared => selected /\ ~stopped)
Fresh == bad # "expired"
Uninterrupted == bad # "interrupted"
Focus == bad # "focus"
Musician == bad # "agent approval"
=============================================================================
