---- MODULE Seqs ----
EXTENDS Integers, Sequences
VARIABLES none, seq, tuple, nested, appended
vars == <<none, seq, tuple, nested, appended>>
Init ==
  /\ none = <<>>
  /\ seq = <<1, 2, 3>>
  /\ tuple = <<1, "a", TRUE>>
  /\ nested = <<<<1>>, <<>>>>
  /\ appended = Append(<<1>>, 2)
Next == UNCHANGED vars
Never == Len(seq) /= 3
====
