# TLA+ checker standard, protocol 0.1

This document is the contract between a client and a TLA+ model checker. A
client is any program that has TLA+ modules to check, like a language that
compiles to TLA+, an editor or a build job. A checker that follows the contract works with every client, and no client
needs code for one checker.

The words "must", "should" and "may" carry their usual meaning in a standard.
"Must" is a requirement, "should" is a strong recommendation and "may" is a
permission.

Here's the whole exchange in one example. The client writes a job folder and
runs the checker's command on that folder:

```
/home/ana/.tla-checkers/github.com/soasme/manyan/0.30.1/bin/manyan-check check /tmp/job-42
```

The checker reads `/tmp/job-42/request.json`, checks the modules of the folder
and writes `/tmp/job-42/result.json`. The client reads that one file, and it
never parses what the checker prints.

## Terms

- The **client** is the program that asks for a check.
- The **checker** is the program that explores the model.
- The **job folder** holds everything about one check: the modules, the
  request and, afterwards, the result.
- The **manifest** is the file `tla-checker.toml`, which describes a checker.
- The **install folder** holds one version of a checker and its manifest.

## Invocation

The `command` of the manifest is an argument vector. The client appends two
arguments to it, the word `check` and the path of the job folder:

```
<command...> check <job-dir>
```

- When the first element of `command` is not an absolute path, the client
  resolves it against the install folder. The client never looks it up on
  `PATH`. A checker that needs an interpreter therefore ships a launcher file.
- The client passes the other elements of `command` unchanged.
- The client passes `<job-dir>` as an absolute path, and it also makes the job
  folder the working directory of the checker.
- The client passes its own environment variables to the checker.

For example, a checker has `command = ["bin/tlc-check"]`. When it is
installed in `/opt/checkers/tlc`, the client runs
`/opt/checkers/tlc/bin/tlc-check check /tmp/job-42`.

### Stopping a checker

The client may stop a checker at any time, for example when a person
interrupts the client or a time limit of the client passes.

1. The client sends the termination signal `SIGTERM` to the checker. On a
   platform without signals, the client ends the process.
2. The checker should then stop its search and the processes that it started.
   It should write a result with the status `unknown` and the reason
   `interrupted`, and exit.
3. The client waits at least 5 seconds. It then ends every process of the
   checker that still runs.

A result that the checker wrote before or after the signal counts. A stopped
checker that left no result has no result, and the client reports that the
check was stopped.

## Job folder

The client creates a new folder for every check. The folder has this layout:

```
<job-dir>/
  request.json        written by the client
  <Module>.tla        root module, or the model in another input format
  <Module>.cfg        TLC configuration file
  <Library>.tla ...   library modules with reference definitions
  result.json         written by the checker
  traces/*.itf.json   written by the checker
```

- All files are UTF-8 text.
- The `.cfg` file uses the format of TLC configuration files. Its statements
  include `INIT`, `NEXT`, `INVARIANT` and `PROPERTY`.
- The `.cfg` file must not contain `CHECK_DEADLOCK`, because the request
  carries that choice.
- Every module that the root module needs is in the job folder, apart from the
  standard modules that the section on library modules lists.
- The checker must not change or delete a file that the client wrote.
- The checker may create files of its own in the job folder. The client
  ignores every file that is not `result.json` or a trace that `result.json`
  names.
- The checker may keep a cache in the cache folder of the user, like compiled
  code. Several checks may run at once, so the cache must stay correct then.
  The checker must not write to its install folder.

## `request.json`

The request carries what a `.cfg` file cannot express. Here's a request with
every field:

```json
{
  "protocol": "0.1",
  "module": "Spec",
  "config": "Spec.cfg",
  "checkDeadlock": false,
  "workers": "auto",
  "maxTraces": 1,
  "requires": ["invariant", "temporal"],
  "timeLimit": 600,
  "options": { "simulate": true, "depth": 20 }
}
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `protocol` | string | required | The protocol version of this document that the client follows. |
| `module` | string | required | The name of the root module. The job folder holds `<module>.tla`. |
| `config` | string | `<module>.cfg` | The file name of the configuration file in the job folder. |
| `input` | object | none | The file that holds the model in another input format. |
| `checkDeadlock` | Boolean | `false` | Whether a reachable state without a successor is a violation. |
| `workers` | integer or `"auto"` | `"auto"` | The number of worker threads. With `"auto"` the checker chooses. |
| `maxTraces` | integer | `1` | The largest number of violations that the checker reports. |
| `requires` | array of strings | `[]` | The capabilities that the check needs. |
| `timeLimit` | integer | none | The number of seconds after which the checker should stop. |
| `options` | object | `{}` | Values for the options that the manifest declares. |

- A checker must ignore a field that it does not know. A later minor version
  of the protocol can then add fields.
- A field that an old checker may not ignore comes with a new capability. The
  client lists in `requires` every capability that the check needs. A checker
  must answer with an error of kind `unsupported` when `requires` holds a
  capability that its manifest lists neither in `capabilities` nor in
  `experimentalCapabilities`. For example, a later version adds
  a field that bounds the search and the capability `bounded`. An old checker
  then refuses the request instead of running an unbounded search.
- `timeLimit` is at least 1. A checker that honors `timeLimit` stops when the time has passed, and it
  answers with the status `unknown` and the reason `timeout`. A checker may
  ignore the field, because the client still stops a checker that runs too
  long.
- A key of `options` is the name of an option of the manifest, and the value
  has the type that the manifest declares. A checker must answer with an error
  of kind `unsupported` for an option that it does not know.
- A checker must answer with an error of kind `protocol` in three cases: the
  request is missing, the request is malformed, or the major version of
  `protocol` is not a version that the checker supports.
- A positive integer in `workers` is at least 1. A checker without the
  `workers` capability may run with one worker whatever the request holds.
- A checker may report fewer violations than `maxTraces`. A checker that
  stops at the first violation always reports one.
- `input` has a `format` and a `file`, both strings. The section on other
  input formats explains them. The example above has no `input`, because its
  model is TLA+.

## `result.json`

The checker writes one result. Here's the result of a check that found a
broken invariant:

```json
{
  "protocol": "0.1",
  "status": "violation",
  "violations": [
    { "kind": "invariant", "name": "Inv", "trace": "traces/violation1.itf.json" }
  ],
  "checker": { "name": "manyan", "version": "0.30.1" },
  "stats": { "distinctStates": 1024, "generatedStates": 6144, "exploredTransitions": 5120, "depth": 11 }
}
```

Here's the result of a check that ran out of time:

```json
{
  "protocol": "0.1",
  "status": "unknown",
  "reason": "timeout",
  "checker": { "name": "manyan", "version": "0.30.1" },
  "stats": { "distinctStates": 48210113, "depth": 23 }
}
```

And here's the result of a check that could not run:

```json
{
  "protocol": "0.1",
  "status": "error",
  "checker": { "name": "manyan", "version": "0.30.1" },
  "error": {
    "kind": "parse",
    "message": "Was expecting \"Expression\" at line 3, column 5",
    "location": { "module": "Spec", "line": 3, "column": 5 }
  }
}
```

| Field | Type | Presence | Meaning |
|---|---|---|---|
| `protocol` | string | required | The protocol version that the checker follows. |
| `status` | string | required | One of `ok`, `violation`, `unknown` and `error`. |
| `checker` | object | required | The `name` and the `version` of the checker that wrote the result. |
| `search` | string | required with `ok` | How much of the model the checker searched: `exhaustive`, `bounded` or `sampled`. |
| `reason` | string | required with `unknown` | Why the checker has no verdict. |
| `message` | string | optional with `unknown` | Text for a person about the reason. |
| `violations` | array | required with `violation` | The violations that the checker found. It is absent or empty with another status. |
| `error` | object | required with `error` | Why the check could not finish. It is absent with another status. |
| `stats` | object | optional | Numbers about the search. |
| `warnings` | array of strings | optional | Texts for a person about doubts that the checker has about its own verdict. |
| `extensions` | object | optional | Data of the checker's own, under a key that is the `name` of the checker. |

- The `checker` of the result names the program that really ran. A client
  should warn when it differs from the `name` and `version` of the manifest,
  because the install folder then holds another checker than its manifest says.
- A client shows every text of `warnings` to the person. For example, a
  checker warns that it found no state at all that the invariant could break.
- A client ignores the `extensions` that it does not know.

### Status

- `ok` means that the checker finished its search and found no violation.
- `violation` means that the checker found at least one violation.
- `unknown` means that the checker stopped without a verdict. The model and
  the request were fine, and the search did not finish.
- `error` means that the checker could not run the check. An error is never
  a verdict about the model.

An `ok` is only as strong as the search behind it, so the result says which
search it was.

| `search` | The checker |
|---|---|
| `exhaustive` | visited every reachable state of the model |
| `bounded` | visited every state that is reachable within a bound, like a number of steps |
| `sampled` | visited the states of some behaviors, like a random simulation does |
| `proof` | proved the properties for every reachable state without visiting them all, like an inductive invariant or IC3 does |

- A client must tell the person when an `ok` did not come from an `exhaustive`
  search.
- A search is still `exhaustive` when a sound reduction let the checker skip
  states, like a symmetry set or a partial-order reduction. A search with
  fingerprints is `exhaustive` too, although two states may collide.
- A checker that left part of the reachable states out for any other reason
  answers `unknown`, not `ok`.
- A simulation that has no bound of its own runs until something stops it, so
  it answers `unknown` with the reason of the stop.

The `reason` of an `unknown` is one of these values.

| `reason` | Meaning |
|---|---|
| `timeout` | The `timeLimit` of the request or a limit of the checker's own passed. |
| `memory` | The checker ran out of memory. |
| `state-limit` | The model has more states than the checker can hold or count. |
| `interrupted` | The client stopped the checker, as the section on stopping describes. |
| `incomplete` | Anything else that kept the search from finishing. |

- A checker may add the `stats` of the search so far to an `unknown`.
- A checker that already found a violation answers `violation`, even when it
  was stopped afterwards.

### Violations

Each violation has a `kind`, and most kinds have a `name` and a `trace`.

| `kind` | Meaning | `name` | `trace` |
|---|---|---|---|
| `invariant` | A reachable state breaks a state predicate. | when known | it ends in the state that breaks the predicate |
| `action` | A reachable step breaks an action property like `[][A]_v`. | when known | it ends in the step that breaks the property |
| `temporal` | A behavior breaks a temporal property. | when known | it is a lasso when the behavior is infinite |
| `deadlock` | A reachable state has no successor and `checkDeadlock` is true. | absent | it ends in the state without a successor |
| `assumption` | An `ASSUME` of the modules is false. | when the assumption has one | absent |
| `postcondition` | The `POSTCONDITION` of the configuration file is false after the search. | when known | absent |

- A checker should write a `trace` for every kind of the table that has one. It
  may leave the trace out only when it has none. For example, a search on a GPU
  may keep only the state that breaks an invariant, not the path to it. A
  client then reports the violation without a counterexample.

- `name` is the identifier exactly as the `.cfg` file writes it after
  `INVARIANT` or `PROPERTY`. The client maps the name back to its own terms.
- A checker should give the `name` of an `invariant`, `action` or `temporal`
  violation. It may leave the name out only when it cannot tell which property
  failed. For example, a symbolic checker may fold all invariants into one
  formula before the search.
- A client must accept a violation without a `name`. It may find the property
  itself, for example by evaluating each invariant in the last state of the
  trace, or it reports the violation without naming the property.
- A checker may report a broken `PROPERTY` with the kind that fits the
  counterexample. For example, TLC reports the property `[](x < 2)` as an
  `invariant` violation with the name of the property. A client therefore
  finds the property by `name`, and it uses `kind` to read the trace.
- `trace` is a path relative to the job folder. It has the form
  `traces/<file>.itf.json`, and we recommend `traces/violation1.itf.json`,
  `traces/violation2.itf.json` and so on.
- The order of the violations carries no meaning.

### Errors

| `kind` | Meaning |
|---|---|
| `parse` | A module cannot be parsed, fails semantic analysis or is missing from the job folder. |
| `config` | The configuration file is missing, is malformed or names something that the modules do not define. |
| `evaluation` | The checker could not evaluate an expression during the search. |
| `typecheck` | The modules do not pass the type checker of a checker that needs types. |
| `unsupported` | The modules, the configuration file or the request use a feature that the checker lacks. |
| `protocol` | The request is missing, is malformed or has an unsupported major protocol version. |
| `internal` | Anything else, like a crash or a missing runtime that the checker depends on. |

- `message` is text for a person. It is required and it is not empty.
- `location` is optional. It has a `line` and either a `module` or a `file`,
  and it may have a `column`. `file` is a file name of the job folder, for an
  error in a file that is not a module, like the `.cfg` file. Lines and columns
  start at 1.
- `trace` is optional. It is the path of a trace that ends in the state where
  the error happened, for example the state in which an `Assert` failed.

### Statistics

Every field of `stats` is optional, and a client must not depend on one.

| Field | Meaning |
|---|---|
| `distinctStates` | The number of distinct states that the checker explored. |
| `generatedStates` | The number of states that the checker computed, where a state counts every time that the checker reaches it. |
| `exploredTransitions` | The number of transitions that the checker explored. The initial states are not transitions. |
| `depth` | The number of states of the longest of the shortest behaviors that reach each state. TLC prints this number as the depth of the state graph. |

For example, a model with the three states `0 → 1 → 2` has
`distinctStates` 3, `generatedStates` 3, `exploredTransitions` 2 and `depth` 3.

- Two checkers agree on these numbers only for an `exhaustive` search.
- With `SYMMETRY` or `VIEW`, a checker counts the states that it tells apart,
  which are fewer than the states of the model.
- `distinctStates` and `generatedStates` are the two numbers of the line that
  TLC prints at the end of a search. `depth` is the number of TLC's last line,
  and it is 1 more than the depth that FuzzTLA records.

### Values that a reader does not know

A later minor version can add a value to a list of this section. A reader of
an older version then reads the new value as follows.

| Field | A reader that does not know the value |
|---|---|
| `status` | refuses the result. A minor version never adds a status. |
| `kind` of a violation | still reports a violation, and shows the `kind` and the `name` as they are |
| `kind` of an error | reads it as `internal` |
| `reason` | reads it as `incomplete` |
| `search` | reads it as `sampled`, the weakest search |

A checker may use a `reason` of its own. A name of its own starts with the
`name` of the checker and a colon, as in `manyan:disk-full`.

### Exit status and output

- The checker must exit with status 0 whenever it wrote `result.json`,
  whatever the `status` of the result is.
- The checker exits with another status only when it could not write the
  result.
- The checker should write `result.json` in one step, for example by renaming
  a finished file, so that the client never reads half a result.
- The client must treat a missing or unreadable `result.json` as an error of
  the checker, whatever the exit status is. The client then shows the end of
  what the checker printed. The client must never report this case as "no
  violation".
- Standard output and standard error are free text for people. The client
  never parses them.

## Traces

A trace is a file in the Informal Trace Format, ITF, which the Apalache team
defined in [ADR-015](https://apalache-mc.org/docs/adr/015adr-trace.html).
Here's the trace of a counter that broke its invariant:

```json
{
  "#meta": {
    "format": "ITF",
    "source": "Counter.tla",
    "violation": { "kind": "invariant", "name": "Inv" }
  },
  "vars": ["x", "even"],
  "states": [
    { "#meta": { "index": 0 }, "x": { "#bigint": "0" }, "even": true },
    { "#meta": { "index": 1 }, "x": { "#bigint": "1" }, "even": false }
  ]
}
```

- `#meta.format` must be the string `ITF`.
- `#meta.violation` must repeat the `kind` of the violation, and its `name`
  when the violation has one.
- `vars` must list every variable of the root module, in any order.
- `states` must hold at least one state. Every state must have exactly the
  variables of `vars`, and it may have a `#meta` object as well.
- The first state must be an initial state of the model, and each next state
  must be a successor of the state before it.

### Lassos

An infinite behavior is written as a lasso, meaning a finite list of states
whose end returns to an earlier state. The field `loop` is the index of the
state that follows the last state. Indexes start at 0.

- A trace with `loop` describes the infinite behavior that repeats the states
  from `loop` to the last state forever.
- A trace without `loop` describes a finite behavior.
- When the behavior stays in its last state forever, `loop` is the index of
  the last state.
- The counterexample of a liveness property is infinite, so its trace must
  have `loop`.

For example, a counter that cycles through 0, 1 and 2 never reaches 5. The
trace has the three states 0, 1 and 2 and `"loop": 0`, because the step after
the state 2 returns to the state at index 0.

### How these traces relate to ITF

Our traces are a profile of ITF, meaning that we fix choices that ITF leaves
to a typed tool and add one field. A reader of plain ITF reads our traces. We
differ from ADR-015 in four places:

- `#meta.violation` is our addition. ADR-015 has no field for the property
  that a trace breaks.
- A checker never writes `#tup`, because an untyped checker cannot tell a
  tuple from a sequence. A reader must still accept `#tup` and read it as a
  JSON array, so that a trace of Apalache can be read.
- A checker writes a record and a function on strings in the same way, as the
  table below shows. Apalache tells them apart by their types.
- A last state never repeats the state at `loop`. Apalache ends a lasso with a
  copy of the loop state, and a reader that takes traces from both removes the
  copy.

The top-level field `params` of ADR-015 is unused, and a reader ignores it. A
record whose field name starts with `#` has no shape, so it is written as
`#unserializable`.

### Value shapes

TLA+ has no types, so a checker cannot always tell a tuple from a sequence or
a record from a function. We therefore fix one shape for every TLA+ value. A
checker writes these shapes even when it knows more about the types.

| TLA+ value | ITF shape | Example |
|---|---|---|
| Boolean | JSON Boolean | `TRUE` becomes `true` |
| string | JSON string | `"ana"` becomes `"ana"` |
| integer | `#bigint` with a decimal string | `-7` becomes `{ "#bigint": "-7" }` |
| finite set | `#set` with an array | `{1, 2}` becomes `{ "#set": [1, 2] }` |
| function with the domain `1..n`, for `n` from 0 up | JSON array | `<<1, "a">>` becomes `[1, "a"]` |
| function whose domain is a non-empty set of strings | JSON object | `[a \|-> 1]` becomes `{ "a": 1 }` |
| any other function | `#map` with an array of pairs | `[i \in {3} \|-> 6]` becomes `{ "#map": [[3, 6]] }` |
| model value | JSON string with its name | `p1` becomes `"p1"` |
| value without a shape, like an infinite set | `#unserializable` with a text | `Nat` becomes `{ "#unserializable": "Nat" }` |

The examples write integers as plain numbers inside other values to stay
short. These rules complete the table:

- Sequences and tuples are the same TLA+ values, which are the functions with
  a domain `1..n`. They all become JSON arrays. The empty sequence `<<>>` is
  also the function with the empty domain, and it becomes `[]`.
- A record is the same TLA+ value as a function whose domain is a set of
  strings. Both become a JSON object, however the module built the value.
- A checker must write every integer as `#bigint`, as ADR-015 requires. A
  client should also accept a plain JSON number, which older tools write.
- A model value and a string with the same text have the same shape, so a
  trace cannot tell `p1` from `"p1"`. A client that needs both in one set must
  give them different texts.
- The elements of a `#set` and the pairs of a `#map` come in any order, and
  they hold no duplicates.
- A variant is a record like `[tag |-> "Some", value |-> 5]`, so it becomes
  `{ "tag": "Some", "value": 5 }`.
- The shapes nest. A set of sequences of records is a `#set` of arrays of
  objects.

The client turns these shapes into its own typed values. For example, take a
client that knows the type of every state variable. It turns an array into a
tuple or a list, an object into a record or a map and `[]` into an empty list,
map or record, as the type says.

## Manifest

The manifest is the file `tla-checker.toml`, written in
[TOML 1.0](https://toml.io/en/v1.0.0). It lives at the root of the checker's
repository, and every install folder holds a copy. A person writes the
manifest, so it is the one file of the standard that is not JSON.

```toml
protocol = "0.1"
name = "manyan"
version = "0.30.1"
command = ["bin/manyan-check"]
compatibility = "tlc"
capabilities = ["invariant", "action", "deadlock", "constraint", "symmetry", "workers"]
# The liveness checker is new.
experimentalCapabilities = ["temporal"]

[options.simulate]
type = "boolean"
default = false
description = "Explore random behaviors instead of every state."

[options.depth]
type = "integer"
description = "The largest number of steps of a behavior."

[install.linux-x86_64]
url = "https://example.org/manyan-0.30.1-linux-x86_64.tar.gz"
sha256 = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"

[install.macos-arm64]
url = "https://example.org/manyan-0.30.1-macos-arm64.tar.gz"
sha256 = "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae"
```

| Field | Type | Presence | Meaning |
|---|---|---|---|
| `protocol` | string | required | The protocol version that the checker follows. |
| `name` | string | required | A short name for messages. |
| `version` | string | required | The version of the checker. It names the install folder. |
| `command` | array of strings | required | The argument vector of the section on invocation. |
| `capabilities` | array of strings | required | What the checker can check. |
| `experimentalCapabilities` | array of strings | optional | What the checker can check, but not yet with confidence in the result. |
| `compatibility` | string | optional | The checker whose behavior this checker follows where TLA+ leaves a result open: `tlc` or `apalache`. |
| `options` | table | optional | The options of the checker's own that a request may set. |
| `install` | table | optional | One archive for each platform. |
| `requirements` | array of strings | optional | What the checker needs on the machine, as text for a person. |
| `inputFormats` | array of strings | optional | The input formats that the checker reads besides TLA+. |

- `version` is a string. Without the quotes, TOML reads `2026-01-05` as a date
  and `1.2` as a number.
- `name` and `version` start with a letter or a digit. After that they use
  only letters, digits and the four characters `.`, `_`, `+` and `-`.
- A client must refuse a manifest whose major `protocol` version it does not
  support.
- A key of `install` is `<os>-<arch>`. The `os` is `linux`, `macos` or
  `windows`, and the `arch` is `x86_64` or `arm64`. The key `any` names an
  archive that runs on every platform, and a client uses it when no key
  matches the platform.
- An entry of `install` has an `https` `url` that ends in `.tar.gz`, `.tgz` or
  `.zip`. Its `sha256` is the SHA-256 digest of the archive in lower-case
  hexadecimal.
- An entry of `install` may have a `strip`, which is the number of leading
  folders that the client removes from every path of the archive. The default
  is 0. For example, an archive that holds `tlx-0.3.3/bin/tlx` needs
  `strip = 1`, and the install folder then holds `bin/tlx`.
- `requirements` lists what the checker needs on the machine and the archive
  doesn't bring, like `"Java 11 or later"`. Each entry is text for a person. A
  client shows the list before it installs and when the command cannot start.
- A checker without `install` can only be installed by hand.
- An option has a `type`, which is `boolean`, `integer`, `number` or `string`.
  It may have a `default` of that type and a `description` for a person. A
  `number` may have a fraction, like `0.25`. The name of an option uses
  lower-case letters, digits and `-`.
- A `string` option may have `choices`, which lists the values that the
  checker accepts. A client refuses any other value.
- A client offers the options to the person without knowing what they mean.
  A command-line client can take them as `depth=20`. A client must refuse an
  option that the manifest does not declare, and a value of another type.
- An option that changes how much of the model is searched also changes the
  `search` of the result. With `simulate` above, the checker answers an `ok`
  with the search `sampled`.
- A reader ignores a key of the manifest that it does not know.

## Capabilities

A capability is a promise about what the checker can check. The client must
refuse a run that needs a capability that the manifest lacks, and it does so
before it runs the checker. For example, a check of a temporal property
needs `temporal`.

| Capability | The checker can |
|---|---|
| `invariant` | check the state predicates of `INVARIANT` |
| `temporal` | check the temporal formulas of `PROPERTY` and write lassos |
| `fairness` | honor the fairness conditions `WF_` and `SF_`, in `SPECIFICATION` and in a property |
| `action` | check the action properties of `PROPERTY`, like `[][A]_v` |
| `deadlock` | find a reachable state without a successor when `checkDeadlock` is true |
| `constraint` | restrict the search with `CONSTRAINT` and `ACTION_CONSTRAINT` |
| `symmetry` | accept `SYMMETRY` and still give correct verdicts for invariants |
| `view` | identify states by the expression of `VIEW` |
| `alias` | write the states of a trace through the expression of `ALIAS` |
| `postcondition` | evaluate `POSTCONDITION` after the search |
| `workers` | run with the number of worker threads that `workers` asks for |

- A client ignores a capability that it does not know.
- A checker lists a capability in `experimentalCapabilities` when it supports
  the feature but its results may still be wrong. No capability appears in both
  lists. For example, a checker that checks invariants well and has a new
  liveness algorithm lists `invariant` in `capabilities` and `temporal` in
  `experimentalCapabilities`.
- A client runs a check that needs an experimental capability, and it must
  warn the user that the result may be incorrect. The warning names the
  capability.
- A checker that meets a feature it lacks must answer with an error of kind
  `unsupported`. It must never skip the feature and answer `ok`.
- Every checker reads `INIT`, `NEXT`, `SPECIFICATION` and `CONSTANT`, which
  need no capability.

## Finding and installing a checker

### Naming a checker

A person names a checker to the client in one of three ways.

| Form | Example | The client reads the manifest from |
|---|---|---|
| repository URL | `https://github.com/soasme/manyan` | the root of the repository |
| manifest URL | `https://example.org/tools/tla-checker.toml` | that URL |
| local folder | `/home/ana/manyan` | `tla-checker.toml` in that folder |

- A URL whose path ends in `.toml` is a manifest URL. Any other URL is a
  repository URL.
- A local folder is an install folder that the client uses in place. The
  client installs nothing for it.
- For a repository on `github.com`, the manifest is at
  `https://raw.githubusercontent.com/<owner>/<repo>/<ref>/tla-checker.toml`.
- For a repository on `gitlab.com`, the manifest is at
  `https://gitlab.com/<namespace>/<repo>/-/raw/<ref>/tla-checker.toml`.
- For a repository on another host, the client asks for the manifest URL.

### Versions

A person may also give a version, which is a tag of the repository.

- With a tag, `<ref>` is the tag.
- Without a tag, `<ref>` is `HEAD`, which is the default branch.
- A tag makes no sense with a manifest URL or a local folder, so the client
  refuses that combination.
- The `version` of the manifest that the client fetched names the install
  folder. The tag and the `version` may differ, as `v0.30.1` and `0.30.1` do.

### Install folder

Every client has one root folder for checkers, and the examples of this
document use `~/.tla-checkers`. Below the root, the layout is part of this standard,
so that clients can share installs and a person can install by hand.

```
<root>/<host>/<path>/<version>/
  tla-checker.toml    the manifest
  ...                 the unpacked archive
```

- `<host>` is the host of the URL in lower case.
- `<path>` is the path of the repository URL without a leading slash, a
  trailing slash or a final `.git`. For a manifest URL, `<path>` is the path
  without its last segment.
- `<version>` is the `version` of the manifest.

For example, version 0.30.1 from `https://github.com/soasme/manyan` goes to
`~/.tla-checkers/github.com/soasme/manyan/0.30.1/`.

A checker is installed when its install folder holds `tla-checker.toml` and
the file that the first element of `command` names.

An install folder never changes after it appeared. The client compares the
manifest that it fetched with the copy in the install folder, byte for byte.
When they differ, the client must refuse to run, and it names the install
folder. A repository then cannot change what a version means after a person
agreed to install it.

For example, a person installed version 0.30.1 last week. The repository then
replaces the archive and its `sha256` and keeps the version. The next run of
the client stops with an error, and nothing new is downloaded.

### Installing

When the checker is not installed, the client may install it from the
manifest.

1. The client picks the entry of `install` for its platform, or the entry
   `any`.
2. The client downloads the archive and compares its SHA-256 digest with
   `sha256`. A different digest ends the install.
3. The client unpacks the archive and removes the `strip` leading folders of
   the entry from every path. What remains becomes the install folder.
4. The client writes the manifest that it fetched to `tla-checker.toml` in the
   install folder.
5. The client makes the install folder appear in one step, for example by
   renaming a finished folder. A failed install then leaves no install folder.

### Consent

An install downloads a program that the client then runs. The client must
therefore ask before it installs.

- On a terminal, the client prints the URL, the `sha256` and the install
  folder, and it asks for a yes or a no. The default answer is no.
- Without a terminal, the client installs only when the person passed an
  explicit option.

### When the checker is missing

The install can be refused, fail or be impossible for the platform. The error
of the client must then give a person or an agent enough to install by hand.
The error must contain:

- the absolute path of the install folder,
- the file name `tla-checker.toml`,
- the absolute path of the command file that must exist,
- and the option that allows the install.

Creating that folder by hand with the manifest and the command file must make
the next run work.

## Library modules

A client often needs operators that TLA+ does not define. The client ships
them as library modules in the job folder, and every operator has a reference
definition in TLA+. A checker can then run every model without knowing the
library.

- The checker provides the standard modules `Naturals`, `Integers`,
  `Sequences`, `FiniteSets` and `TLC`. The client must not ship a module with
  one of these names.
- The client must ship every other module that the root module extends or
  instantiates, directly or through another module.
- The checker must respect the TLA+ definitions in the supplied modules.

## Other input formats

Every checker reads TLA+, and TLA+ is the only input that every client can
count on. Some checkers also read a model in another format, and a client
that already has the model in that format can skip the translation to TLA+.
For example, Apalache reads its own JSON form of a module, which carries the
types that TLA+ text keeps only in comments.

The standard defines the way to ask for another format, and it defines no
format. The project that owns a format chooses the name and documents what
the job folder holds.

- The manifest lists in `inputFormats` the names of the formats that the
  checker reads besides TLA+. A name is a lower-case word like
  `apalache-json`.
- A request for another format has an `input` with the `format` and the
  `file` that holds the model in the job folder. The job folder then needs no
  `<module>.tla`.
- A client must not send a format that the manifest lacks. A client that
  cannot use any format of the manifest sends TLA+.
- A checker must answer with an error of kind `unsupported` when `input`
  names a format that its manifest lacks. It must never ignore `input` and
  read a `.tla` file instead.
- The rest of the contract stays the same: `module` names the root module,
  the request keeps its other fields, and the result and the traces follow
  this document.
- The documentation of a format says whether the job folder still holds the
  `.cfg` file and library modules. Without a statement, the job folder holds
  both.

For example, a manifest has `inputFormats = ["apalache-json"]`. A client that
holds the model in this format writes `Spec.json` and sends this `input`:

```json
{ "format": "apalache-json", "file": "Spec.json" }
```

A client that knows only TLA+ sends no `input` to the same checker, and it
writes `Spec.tla`.

## Protocol versions

A protocol version is `<major>.<minor>`, and this document describes `0.1`.

- A new minor version only adds optional fields, capabilities and values of
  the lists whose unknown values the section on `result.json` gives a reading
  for.
- A minor version never adds a field that an older checker may not ignore,
  unless the field comes with a capability that the client puts in `requires`.
- Before version `1.0`, a minor version may still break these rules. We say so
  in the change log when one does.
- Any other change needs a new major version.
- A checker must refuse a request with another major version, with an error of
  kind `protocol`.
- A client must refuse a manifest or a result with another major version.
- The `protocol` of the result is the version of the checker, not an echo of
  the request.

For example, a checker of protocol `0.1` accepts a request of `0.3` and
ignores the fields it does not know. The same checker refuses a request of
`1.0`.

## What TLA+ leaves open

Two checkers that both follow this standard can still disagree on a model,
because TLA+ and its tools leave some results open. This standard does not
settle them. A checker names the tool that it follows in `compatibility`, and
a client should not expect two checkers of different `compatibility` to agree
on these points:

- which value `CHOOSE` picks when several values fit, and which arm a `CASE`
  takes when several guards hold;
- the order in which the elements of a set are visited, which a fold over a
  set can observe;
- the width of integers, which is 32 bits in TLC and unbounded in Apalache;
- whether an evaluation error stops the search, like a function that is
  applied outside its domain in a branch that another checker never evaluates.

[FuzzTLA](https://github.com/tlaplus/model-checker-hardening) tests checkers
on these semantics, and it documents the differences that it knows between TLC
and Apalache. Our suite tests the contract of this document and not the
semantics of TLA+. A checker's authors should run both, and the
[TLA+ Arena](https://github.com/soasme/tlaplus-arena) publishes the results of
FuzzTLA for every checker that joined.

## Checkers that follow TLC's command line

Most new checkers already accept TLC's command line, exit with TLC's statuses
and print TLC's last lines, since FuzzTLA and the arena drive them that way.
A wrapper for a checker of this kind fills the result from the exit status with this
table. FuzzTLA and the arena name the verdicts in the last two columns.

| Exit status | Result | FuzzTLA | Arena |
|---|---|---|---|
| 0 | `ok` | pass | pass |
| 10 | `violation` of kind `assumption` or `postcondition` | counterexample | violation |
| 11 | `violation` of kind `deadlock` | counterexample | violation |
| 12 | `violation` of kind `invariant` | counterexample | violation |
| 13 | `violation` of kind `temporal` or `action` | counterexample | violation |
| 14 | `error` of kind `evaluation`, for a failed `Assert` | counterexample | violation |
| 75 to 77 | `error` of kind `evaluation` | fail 75, `spec_eval` | error |
| 120 | `error` of kind `typecheck` | fail 120, `typecheck` | error |
| 150 | `error` of kind `parse` | fail 150, `parse` | unsupported |
| 151 | `error` of kind `config` | fail 150, `parse` | unsupported |
| 152 | `unknown` with the reason `state-limit` | crash | error |
| 255 | `error` of kind `internal`, unless the output says more | crash | crash |
| a signal, or any other status | `error` of kind `internal` | crash | crash |
| stopped at a time limit | `unknown` with the reason `timeout` | crash | timeout |
| stopped at a memory limit | `unknown` with the reason `memory` | crash | out of memory |

The table is a start and not the whole wrapper. Status 255 covers an
evaluation error, a full memory and a full state set in several checkers, and
no version of TLC that we read returns 152. A wrapper therefore also reads
what the program prints, or its JSON report when it has one.

The exit status of the checker itself stays 0 under this standard, as the
section on the exit status says. The statuses of the table belong to the
program that a wrapper runs.

## Conformance

A checker conforms when the suite in `conformance/` passes for its install
folder. `schemas/checker.tsp` describes the manifest, the request and the result, and
`schemas/checker.schema.json` is the JSON Schema that is generated from it.
This document wins where a schema and the document disagree.

The suite checks the format of a trace, its variables and the shapes of its
values. It also checks the first and last states, the minimum length and the
loop index. The suite does
not check that each state is a successor of the state before it. That rule
still binds a checker, although no case enforces it.

For example, a counterexample goes through `x = 0`, `x = 1` and `x = 2`. A
trace that replaces the middle state with `x = 7` still passes the suite, and
it breaks the rule.

Every case of the suite sends TLA+. The suite checks that a checker refuses a
format that it doesn't list, and it can't check how a checker reads its other
formats.
