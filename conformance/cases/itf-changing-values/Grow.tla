---- MODULE Grow ----
EXTENDS Integers, Sequences
VARIABLES log, seen, count
Init ==
  /\ log = <<>>
  /\ seen = {}
  /\ count = [i \in {0} |-> 0]
Next ==
  /\ log' = Append(log, Len(log))
  /\ seen' = seen \union {Len(log)}
  /\ count' = [i \in DOMAIN count \union {Len(log) * 2} |-> Len(log)]
Never == Len(log) < 2
====
