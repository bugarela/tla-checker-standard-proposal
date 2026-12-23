---- MODULE Grid ----
EXTENDS Integers
VARIABLES a, b, c
Init == a = 0 /\ b = 0 /\ c = 0
Next ==
  \/ a < 19 /\ a' = a + 1 /\ UNCHANGED <<b, c>>
  \/ b < 19 /\ b' = b + 1 /\ UNCHANGED <<a, c>>
  \/ c < 19 /\ c' = c + 1 /\ UNCHANGED <<a, b>>
Inv == a + b + c < 57
====
