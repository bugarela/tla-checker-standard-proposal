---- MODULE ModelKeys ----
EXTENDS Integers
CONSTANT Procs
VARIABLE votes
Init == votes = [p \in Procs |-> 0]
Next == UNCHANGED votes
Never == \A p \in Procs : votes[p] /= 0
====
