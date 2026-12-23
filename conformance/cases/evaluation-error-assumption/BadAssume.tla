---- MODULE BadAssume ----
EXTENDS Integers
f == [i \in {1} |-> i]
ASSUME f[2] = 2
VARIABLE x
Init == x = 0
Next == x' = x
====
