---- MODULE Start ----
VARIABLE x
Init == x \in {"a", "b"}
Next == x' = x
Inv == x = "a"
====
