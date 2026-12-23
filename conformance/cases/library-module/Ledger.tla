---- MODULE Ledger ----
EXTENDS Integers, Sequences, SeqLib
VARIABLES log, total, newestFirst
Init == log = <<>> /\ total = 0 /\ newestFirst = <<>>
Next ==
  /\ log' = Append(log, Len(log) + 1)
  /\ total' = SumSeq(log')
  /\ newestFirst' = Reverse(log')
Inv == total < 6
====
