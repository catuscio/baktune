-------------------------- MODULE Draft --------------------------
EXTENDS Naturals
CONSTANTS CheckToken, CheckProject, CheckRender
Clients == {1,2}
VARIABLES draft, nonce, project, seen, bad
vars == <<draft, nonce, project, seen, bad>>
Init == /\ draft = 0 /\ nonce = 0 /\ project = 0
        /\ seen = [c \in Clients |-> <<0,0>>] /\ bad = "ok"
Open(c) == /\ seen' = [seen EXCEPT ![c] = <<draft,project>>]
           /\ UNCHANGED <<draft,nonce,project,bad>>

\* Saving and explicitly discarding take the same project lock.
Write(c,discard) ==
  /\ nonce < 3
  /\ CheckToken => seen[c][1] = draft
  /\ CheckProject => seen[c][2] = project
  /\ nonce' = nonce + 1
  /\ draft' = IF discard THEN 0 ELSE nonce'
  /\ bad' = IF seen[c][1] # draft THEN "stale draft"
            ELSE IF seen[c][2] # project THEN "stale project" ELSE bad
  /\ seen' = [seen EXCEPT ![c] = <<draft',project>>]
  /\ UNCHANGED project

\* A prepared take can be reused. Only a successful manual render of
\* exactly the stored rows with the current token consumes that draft.
Render(c,kind) ==
  /\ project < 2
  /\ LET success == kind # "failed"
         exact == kind = "manual" /\ seen[c][1] = draft /\ draft # 0
         remove == exact \/ (~CheckRender /\ draft # 0)
     IN /\ draft' = IF remove THEN 0 ELSE draft
        /\ bad' = IF remove /\ ~exact THEN "lost draft" ELSE bad
        /\ project' = IF success THEN project + 1 ELSE project
        /\ seen' = [seen EXCEPT ![c] =
                          <<IF exact THEN 0 ELSE seen[c][1],project'>>]
  /\ UNCHANGED nonce
Next == \/ \E c \in Clients : Open(c) \/ Write(c,TRUE) \/ Write(c,FALSE)
        \/ \E c \in Clients, k \in {"manual","different","proposal","failed"} :
              Render(c,k)
Safety == bad = "ok" /\ draft <= nonce
===================================================================
