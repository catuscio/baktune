---------------------------- MODULE Release ----------------------------
EXTENDS Naturals
CONSTANTS RequireFiles, RequireSnapshot, PreserveOld
VARIABLES phase, revision, staged, prior, found, bad
vars == <<phase, revision, staged, prior, found, bad>>
Init == /\ phase = "idle" /\ revision = 1 /\ staged = 0
        /\ prior = TRUE /\ found = "none" /\ bad = FALSE
Start == /\ phase = "idle" /\ phase' = "render"
         /\ staged' = revision /\ UNCHANGED <<revision,prior,found,bad>>
Change == /\ revision = 1 /\ revision' = 2 /\ found' = "none"
          /\ phase # "audit"
          /\ UNCHANGED <<phase,staged,prior,bad>>
CommitAudit == /\ phase = "render" /\ staged = revision
               /\ phase' = "audit" /\ UNCHANGED <<revision,staged,prior,found,bad>>
Publish == /\ phase = "audit" /\ phase' = "published"
           /\ UNCHANGED <<revision,staged,prior,found,bad>>
Interrupt == /\ phase \in {"render","audit"}
             /\ phase' = IF phase = "audit" THEN "orphan" ELSE "idle"
             /\ prior' = (prior /\ PreserveOld)
             /\ UNCHANGED <<revision,staged,found,bad>>
Resume == /\ phase \in {"orphan","published"}
          /\ LET useNew == (phase = "published" \/ ~RequireFiles)
                            /\ (staged = revision \/ ~RequireSnapshot)
              IN /\ found' = IF useNew THEN "new"
                              ELSE IF prior /\ revision = 1 THEN "old" ELSE "none"
                 /\ bad' = (bad \/ (useNew /\ (phase # "published" \/ staged # revision)))
          /\ UNCHANGED <<phase,revision,staged,prior>>
Next == Start \/ Change \/ CommitAudit \/ Publish \/ Interrupt \/ Resume
Safety == prior /\ ~bad /\ (found = "old" => revision = 1)
========================================================================
