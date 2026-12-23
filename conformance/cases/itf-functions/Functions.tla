---- MODULE Functions ----
EXTENDS Integers
VARIABLES byInt, byBool, byTuple, bySet, fromZero, fromOne, noDomain
vars == <<byInt, byBool, byTuple, bySet, fromZero, fromOne, noDomain>>
Init ==
  /\ byInt = [i \in {3, 5} |-> 2 * i]
  /\ byBool = [b \in BOOLEAN |-> IF b THEN 1 ELSE 0]
  /\ byTuple = [p \in {<<1, 2>>, <<3, 4>>} |-> "v"]
  /\ bySet = [s \in {{1}} |-> "one"]
  /\ fromZero = [i \in 0..1 |-> "a"]
  /\ fromOne = [i \in 1..3 |-> i * i]
  /\ noDomain = [i \in {} |-> i]
Next == UNCHANGED vars
Never == byInt[3] /= 6
====
