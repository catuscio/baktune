------------------------------ MODULE TimingPlan ------------------------------
EXTENDS Integers, Sequences
CONSTANT Omit
VARIABLES left, right, refs, widths
vars == <<left,right,refs,widths>>
Dry == <<3,5,6,10>>
Targets == <<3,7>>
Pocket == <<0,1>>
Protected == 8
ScreenOnly == 1
Dist(a,b) == IF a > b THEN a-b ELSE b-a
Unique(i,r) ==
    IF r=0 THEN TRUE
    ELSE LET gap == Dist(Dry[i],Targets[r]) IN
         /\ gap # 0
         /\ \A j \in 1..Len(Targets) \ {r} : Dist(Dry[i],Targets[j]) > gap
         /\ \A j \in 1..Len(Dry) \ {i} : Dist(Dry[j],Targets[r]) > gap
Improves(i,d,r) ==
    IF r=0 \/ d=0 THEN TRUE
    ELSE LET goal == Targets[r]+Pocket[r] IN Dist(Dry[i]+d,goal) < Dist(Dry[i],goal)
Clear(i,w) == Dist(Dry[i],Protected) > w
N == Len(left)
Guard(s,p) == Omit = s \/ p
Init == /\ left = <<>> /\ right = <<>> /\ refs = <<>> /\ widths = <<>>
Step == /\ N < 4
        /\ \E d,e \in -2..2, r \in 0..2, w \in 1..2 :
           /\ Guard("Linked", d=e)
           /\ Guard("Ordered", IF N=0 THEN TRUE ELSE Dry[N+1]+d > Dry[N]+left[N])
           /\ Guard("Ornaments", IF N=2 THEN d=left[N] ELSE TRUE)
           /\ Guard("Safe", (N # 3 \/ d=0) /\ (N # 0 \/ d # -2))
           /\ Guard("Monotone", r=0 \/ \A j \in 1..N : refs[j]<r)
           /\ Guard("Stable", d=0 \/ Unique(N+1,r))
           /\ Guard("Residual", Improves(N+1,d,r))
           /\ Guard("NoCollateral", d=0 \/ Clear(N+1,w))
           /\ Guard("Rechecked", d=0 \/ Dist(Dry[N+1],ScreenOnly) > w)
           /\ left'=Append(left,d) /\ right'=Append(right,e)
           /\ refs'=Append(refs,r)
           /\ widths'=Append(widths,w)
Next == Step \/ (N=4 /\ UNCHANGED vars)
Linked == left=right
Ordered == \A j \in 2..N : Dry[j]+left[j] > Dry[j-1]+left[j-1]
Ornaments == IF N<3 THEN TRUE ELSE left[2]=left[3]
Safe == (IF N=4 THEN left[4]=0 ELSE TRUE) /\ (IF N=0 THEN TRUE ELSE left[1] # -2)
Monotone == \A i,j \in 1..N : (i<j /\ refs[j] # 0) => refs[i]<refs[j]
Stable == \A i \in 1..N : left[i] # 0 => Unique(i,refs[i])
Residual == \A i \in 1..N : Improves(i,left[i],refs[i])
NoCollateral == \A i \in 1..N : left[i] # 0 => Clear(i,widths[i])
Rechecked == \A i \in 1..N : left[i] # 0 => Dist(Dry[i],ScreenOnly) > widths[i]
=============================================================================
