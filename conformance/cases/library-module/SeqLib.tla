---- MODULE SeqLib ----
(* A library module as a client ships it: every operator has a definition in *)
(* TLA+, and a checker that knows the module may compute them natively.      *)
EXTENDS Integers, Sequences

RECURSIVE SumSeq(_)
SumSeq(s) == IF s = <<>> THEN 0 ELSE Head(s) + SumSeq(Tail(s))

Reverse(s) == [i \in 1..Len(s) |-> s[Len(s) + 1 - i]]
====
