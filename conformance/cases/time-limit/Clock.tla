---- MODULE Clock ----
EXTENDS Integers
VARIABLES a, b, c, d
Init == a = 0 /\ b = 0 /\ c = 0 /\ d = 0
Next ==
  \/ a' = (a + 1) % 1000 /\ UNCHANGED <<b, c, d>>
  \/ b' = (b + 1) % 1000 /\ UNCHANGED <<a, c, d>>
  \/ c' = (c + 1) % 1000 /\ UNCHANGED <<a, b, d>>
  \/ d' = (d + 1) % 1000 /\ UNCHANGED <<a, b, c>>
====
