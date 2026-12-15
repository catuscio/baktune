--------------------------- MODULE Authorization ---------------------------
EXTENDS Naturals
CONSTANTS UserOnly, CheckInputs, RejectFailed, RejectUnknown, BindOutput,
          HonorCancel, AtomicPublish

\* One proposal binds the initial source and edit map. A new proposal would
\* be a new attempt. The previous delivery is outside this namespace.
VARIABLES actor, changed, staged, verdict, output, cancelled, visible
vars == <<actor, changed, staged, verdict, output, cancelled, visible>>
Init == /\ actor = "none" /\ changed = {} /\ staged = 0
        /\ verdict = "pending" /\ output = "original"
        /\ cancelled = FALSE /\ visible = 0

Approve(who) ==
    /\ actor = "none" /\ (~UserOnly \/ who = "user")
    /\ actor' = who
    /\ UNCHANGED <<changed, staged, verdict, output, cancelled, visible>>

Change(input) ==
    /\ input \notin changed /\ changed' = changed \cup {input}
    /\ UNCHANGED <<actor, staged, verdict, output, cancelled, visible>>

Stage ==
    /\ actor # "none" /\ staged < 2 /\ ~cancelled
    /\ staged' = staged + 1
    /\ visible' = IF AtomicPublish THEN 0 ELSE staged'
    /\ UNCHANGED <<actor, changed, verdict, output, cancelled>>

\* Verdict summarizes all mandatory checks on the original staged bundle.
Validate ==
    /\ staged = 2 /\ verdict = "pending" /\ ~cancelled
    /\ verdict' \in {"pass", "failed", "unknown"}
    /\ UNCHANGED <<actor, changed, staged, output, cancelled, visible>>

Replace ==
    /\ verdict # "pending" /\ output = "original"
    /\ output' = "replacement"
    /\ UNCHANGED <<actor, changed, staged, verdict, cancelled, visible>>

Cancel ==
    /\ ~cancelled /\ cancelled' = TRUE
    /\ UNCHANGED <<actor, changed, staged, verdict, output, visible>>

Publish ==
    /\ staged = 2 /\ verdict # "pending"
    /\ (~CheckInputs \/ changed = {})
    /\ (~RejectFailed \/ verdict # "failed")
    /\ (~RejectUnknown \/ verdict # "unknown")
    /\ (~BindOutput \/ output = "original")
    /\ (~HonorCancel \/ ~cancelled)
    /\ visible' = staged
    /\ UNCHANGED <<actor, changed, staged, verdict, output, cancelled>>

Next == \/ /\ visible = 0
           /\ \/ \E who \in {"user", "agent"} : Approve(who)
              \/ \E input \in {"source", "editMap"} : Change(input)
              \/ Stage \/ Validate \/ Replace \/ Cancel \/ Publish
        \/ UNCHANGED vars

UserApproval == actor \in {"none", "user"}
Complete == visible \in {0, 2}
Fresh == visible > 0 => changed = {}
Passed == visible > 0 => verdict = "pass"
SameOutput == visible > 0 => output = "original"
NoCancelledDelivery == cancelled => visible = 0
=============================================================================
