---- MODULE Records ----
EXTENDS Integers
VARIABLES person, nested, variant, stringFunction
vars == <<person, nested, variant, stringFunction>>
Init ==
  /\ person = [name |-> "ana", age |-> 30]
  /\ nested = [inner |-> [flag |-> TRUE]]
  /\ variant = [tag |-> "Some", value |-> 5]
  /\ stringFunction = [key \in {"a", "b"} |-> 1]
Next == UNCHANGED vars
Never == person.age /= 30
====
