---- MODULE Safe ----
EXTENDS Integers
VARIABLE x
Init == x = 0
Next == x' = x + 1
Small == x < 2
Spec == Init /\ [][Next]_x
AlwaysSmall == []Small
====
