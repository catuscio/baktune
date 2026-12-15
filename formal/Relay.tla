---------------------------- MODULE Relay ----------------------------
EXTENDS Naturals
CONSTANTS CheckOwner, CheckEpoch, CheckDelivery
VARIABLES online, epoch, request, taken, bad
vars == <<online, epoch, request, taken, bad>>
Init == /\ online = FALSE /\ epoch = 0 /\ request = 0
        /\ taken = FALSE /\ bad = FALSE
Pair == /\ ~online /\ epoch < 2
        /\ online' = TRUE /\ epoch' = epoch + 1
        /\ UNCHANGED <<request,taken,bad>>
Drop == /\ online /\ online' = FALSE
        /\ UNCHANGED <<epoch,request,taken,bad>>
Send == /\ online /\ request # epoch
        /\ request' = epoch /\ taken' = FALSE
        /\ UNCHANGED <<epoch,online,bad>>
Poll(who) == /\ online /\ request > 0
             /\ (~CheckOwner \/ who = "owner")
             /\ (~CheckEpoch \/ request = epoch)
             /\ (~CheckDelivery \/ ~taken)
             /\ bad' = (bad \/ who # "owner" \/ request # epoch \/ taken)
             /\ taken' = TRUE /\ UNCHANGED <<epoch,online,request>>
Next == Pair \/ Drop \/ Send \/ Poll("owner") \/ Poll("other") \/ UNCHANGED vars
Spec == Init /\ [][Next]_vars
Safety == ~bad
======================================================================
