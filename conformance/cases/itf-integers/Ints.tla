---- MODULE Ints ----
EXTENDS Integers
VARIABLES small, zero, negative, large, negativeLarge
vars == <<small, zero, negative, large, negativeLarge>>
Init ==
  /\ small = 42
  /\ zero = 0
  /\ negative = -7
  /\ large = 2147483647
  /\ negativeLarge = -2147483647
Next == UNCHANGED vars
Never == small /= 42
====
