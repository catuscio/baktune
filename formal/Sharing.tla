----------------------------- MODULE Sharing -----------------------------
EXTENDS Naturals
CONSTANT Omit
Guard(name, predicate) == Omit = name \/ predicate

\* Connections 1 and 3 use the same directory. Tokens are unique. The
\* changes since the last share model distinct file identities, including
\* changes which return a decision to its original value.
Folder(epoch) == IF epoch = 2 THEN "B" ELSE "A"
Changes == {"project", "source", "decision"}
VARIABLES epoch, last, token, changed, inFlight, bad
vars == <<epoch, last, token, changed, inFlight, bad>>

Init ==
    /\ epoch = 1 /\ last = 0 /\ token = 0 /\ changed = {}
    /\ inFlight = 0 /\ bad = "none"

Reconnect ==
    /\ epoch < 3 /\ epoch' = epoch + 1
    /\ token' = 0 /\ changed' = {}
    /\ UNCHANGED <<last, inFlight, bad>>

Share ==
    /\ last < 2 /\ last' = last + 1 /\ token' = last + 1
    /\ changed' = {}
    /\ UNCHANGED <<epoch, inFlight, bad>>

Edit(file) ==
    /\ token # 0 /\ file \notin changed
    /\ changed' = changed \cup {file}
    /\ UNCHANGED <<epoch, last, token, inFlight, bad>>

\* The installed client checks both the folder and its identity before
\* starting a tool and again before returning its result.
Start(client) ==
    /\ client <= epoch /\ inFlight = 0 /\ Folder(client) = Folder(epoch)
    /\ Guard("client", client = epoch)
    /\ inFlight' = client
    /\ bad' = IF client # epoch THEN "old client" ELSE bad
    /\ UNCHANGED <<epoch, last, token, changed>>
Return ==
    /\ inFlight # 0
    /\ inFlight' = 0
    /\ bad' = IF Guard("return", inFlight = epoch) /\ inFlight # epoch
               THEN "stale result" ELSE bad
    /\ UNCHANGED <<epoch, last, token, changed>>

\* A proposal, note or cancellation needs a fresh share as well as the
\* matching token. A delayed stop may only clear the share it observed.
Reply(observed) ==
    /\ token # 0 /\ observed \in 1..last
    /\ Guard("token", observed = token)
    /\ \A k \in Changes : Guard(k, k \notin changed)
    /\ Omit # "reply"
    /\ bad' = IF observed # token THEN "wrong reply"
               ELSE IF changed # {} THEN CHOOSE k \in changed : TRUE ELSE bad
    /\ UNCHANGED <<epoch, last, token, changed, inFlight>>
Stop(observed) ==
    /\ token # 0 /\ observed \in 1..last
    /\ Guard("stop", observed = token)
    /\ token' = 0 /\ changed' = {}
    /\ bad' = IF observed # token THEN "wrong stop" ELSE bad
    /\ UNCHANGED <<epoch, last, inFlight>>

Next == \/ Reconnect \/ Share \/ Return
        \/ \E c \in 1..3 : Start(c)
        \/ \E file \in Changes : Edit(file)
        \/ \E seen \in 1..2 : Reply(seen) \/ Stop(seen)
        \/ UNCHANGED vars

Safety == bad = "none"
Usable == /\ (inFlight = 0 => ENABLED Start(epoch))
          /\ (token # 0 => ENABLED Stop(token))
          /\ (token # 0 /\ changed = {} => ENABLED Reply(token))
=============================================================================
