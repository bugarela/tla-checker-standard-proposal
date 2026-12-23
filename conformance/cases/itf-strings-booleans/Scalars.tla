---- MODULE Scalars ----
VARIABLES word, empty, spaced, quoted, yes, no
vars == <<word, empty, spaced, quoted, yes, no>>
Init ==
  /\ word = "hello"
  /\ empty = ""
  /\ spaced = "two words"
  /\ quoted = "say \"hi\""
  /\ yes = TRUE
  /\ no = FALSE
Next == UNCHANGED vars
Never == ~yes
====
