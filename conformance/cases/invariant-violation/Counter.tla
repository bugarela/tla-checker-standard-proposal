---- MODULE Counter ----
EXTENDS Integers
VARIABLES x, even
Init == x = 0 /\ even = TRUE
Next == x' = x + 1 /\ even' = ~even
Inv == x < 3
====
