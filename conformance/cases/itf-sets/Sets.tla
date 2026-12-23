---- MODULE Sets ----
EXTENDS Integers
VARIABLES none, ints, strings, bools, interval, nested, built
vars == <<none, ints, strings, bools, interval, nested, built>>
Init ==
  /\ none = {}
  /\ ints = {3, 1, 2}
  /\ strings = {"a", "b"}
  /\ bools = BOOLEAN
  /\ interval = 1..3
  /\ nested = {{1}, {1, 2}, {}}
  /\ built = {2 * i : i \in {n \in 1..2 : TRUE}}
Next == UNCHANGED vars
Never == none /= {}
====
