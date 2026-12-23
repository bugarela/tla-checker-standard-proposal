---- MODULE Assume ----
EXTENDS Integers
CONSTANT N
ASSUME NIsPositive == N > 0
VARIABLE x
Init == x = N
Next == x' = x
====
