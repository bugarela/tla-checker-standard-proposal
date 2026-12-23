---- MODULE Unbounded ----
EXTENDS Integers
VARIABLE x
Init == x = 0
Next == x' = x + 1
Bound == x < 10
Inv == x <= 10
====
