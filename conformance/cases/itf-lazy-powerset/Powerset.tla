---- MODULE Powerset ----
EXTENDS Integers
VARIABLE s
Init == s = SUBSET (1..7)
Next == UNCHANGED s
Never == {} \notin s
====
