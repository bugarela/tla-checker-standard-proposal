---- MODULE Nested ----
EXTENDS Integers
VARIABLES queue, owners, option, index
vars == <<queue, owners, option, index>>
Init ==
  /\ queue = <<[id |-> 1, tags |-> {"x", "y"}], [id |-> 2, tags |-> {}]>>
  /\ owners = [i \in {10, 20} |-> {<<i, "o">>}]
  /\ option = [tag |-> "Some", value |-> [tag |-> "Pair", value |-> <<1, {TRUE}>>]]
  /\ index = [key \in {"a", "b"} |-> [p \in {<<1, 1>>} |-> <<[n |-> 1]>>]]
Next == UNCHANGED vars
Never == queue = <<>>
====
