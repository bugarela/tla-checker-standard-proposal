---- MODULE Tokens ----
EXTENDS TLC
CONSTANT Procs
VARIABLE holder
Symmetric == Permutations(Procs)
Init == holder = {}
Next == \E p \in Procs : holder = {} /\ holder' = {p}
NobodyHolds == holder = {}
====
