---- MODULE Apply ----
EXTENDS Integers
VARIABLE x
f == [i \in {1, 2} |-> i + 1]
Init == x = 1
Next == x' = f[x]
====
