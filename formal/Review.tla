------------------------------ MODULE Review ------------------------------
EXTENDS Naturals, TLC

CONSTANTS Limit, GuardAtomic, GuardRevision, GuardPublish, GuardFlag
Sections == {1,2}
Versions == {"none","A","B","C"}
Rows == [choice: Versions, flag: BOOLEAN]
Empty == [choice |-> "none", flag |-> FALSE]

\* A request may come from any older window. Writer serialization allows
\* only one staged save. Rename and locked publication are linearization points.
IdleTmp == [section |-> 1, row |-> Empty, base |-> Limit+1]
IdleJob == [base |-> Limit+1, rows |-> [s \in Sections |-> Empty]]
VARIABLES saved, rev, tmp, job, bad
vars == <<saved, rev, tmp, job, bad>>

Init == /\ saved = [s \in Sections |-> Empty]
        /\ rev = 0 /\ tmp = IdleTmp /\ job = IdleJob /\ bad = "ok"

Stage(s,r,v) ==
    /\ tmp = IdleTmp /\ rev < Limit
    /\ (~GuardRevision \/ v = rev)
    /\ tmp' = [section |-> s, row |-> r, base |-> v]
    /\ UNCHANGED <<saved,rev,job,bad>>

Commit ==
    /\ tmp # IdleTmp
    /\ saved' = [saved EXCEPT ![tmp.section] = tmp.row]
    /\ rev' = rev + 1
    /\ bad' = IF tmp.base # rev THEN "stale save" ELSE bad
    /\ tmp' = IdleTmp /\ UNCHANGED job

\* A crash or cancellation before rename discards only the pending write.
Discard == /\ tmp # IdleTmp /\ tmp' = IdleTmp
           /\ saved' = IF GuardAtomic THEN saved ELSE [saved EXCEPT ![tmp.section] = tmp.row]
           /\ bad' = IF saved' # saved THEN "uncommitted recovery" ELSE bad
           /\ UNCHANGED <<rev,job>>

\* For the immutable example, matching hashes are checked before rendering.
\* A mismatch or unapproved version cannot start a job.
Render == /\ job = IdleJob
          /\ \A s \in Sections : saved[s].choice # "none" /\ (~GuardFlag \/ ~saved[s].flag)
          /\ job' = [base |-> rev, rows |-> saved]
          /\ UNCHANGED <<saved,rev,tmp,bad>>

Finish == /\ job # IdleJob
          /\ job' = IdleJob
          /\ bad' = IF GuardPublish /\ job.base # rev THEN bad
                    ELSE IF job.base # rev \/ job.rows # saved THEN "stale output"
                    ELSE IF \E s \in Sections : saved[s].flag \/ saved[s].choice = "none"
                         THEN "unresolved output" ELSE bad
          /\ UNCHANGED <<saved,rev,tmp>>

\* Read-only MCP, audition, and reopening the committed snapshot stutter.
Next == \/ \E s \in Sections, r \in Rows, v \in 0..rev : Stage(s,r,v)
        \/ Commit \/ Discard \/ Render \/ Finish
        \/ UNCHANGED vars

TypeOK == saved \in [Sections -> Rows] /\ rev \in 0..Limit
Safety == bad = "ok"
=============================================================================
