---- MODULE Counter ----
EXTENDS Integers
VARIABLE x
Init == x = 0
Next == x' = (x + 1) % 5
Spec == Init /\ [][Next]_x
NeverGrows == [][x' <= x]_x
====
