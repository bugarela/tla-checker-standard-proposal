# TLA+ checker standard

> [!WARNING]
> This is a proposal that is still under discussion. It is not an established
> standard yet, and any part of it may change.

Suppose you've written a new TLA+ model checker. What would it take for
people to use it from the Quint CLI or their favorite editor? Today, each
of those tools needs its own code to run your checker and read the results.

We propose a common interface for TLA+ model checkers. As a checker author,
you implement the interface once. Then any tool that uses the interface can
run your checker and show users a counterexample when a property fails.

Without a common interface, every frontend needs code for every checker.
With one, each tool implements its side once:

![Today every frontend has its own code for every checker. With the standard, frontends and checkers each implement one interface.](diagrams/why.svg)

## How it fits together

For each check, one frontend runs one model checker. They exchange files
in the same job folder.

The frontend writes `request.json` and the model. Every checker accepts
TLA+ with a `.cfg` file. If the checker lists another format in its
[manifest](#what-a-checker-can-offer-beyond-the-common-ground), the frontend
can use that format instead.

![Frontends write the inputs: request.json, the model in one of the formats the checker reads, and optional options. Model checkers write the outputs: result.json and an optional ITF trace.](diagrams/exchange.svg)

The checker always writes `result.json`. When the checker has a
counterexample, it also writes an ITF trace and includes the path to
the trace in `result.json`.

## Quick start for a checker author

Here's what your checker needs to follow the standard. [SPEC.md](SPEC.md) has
the details of every step.

1. **Add a manifest.** Put a `tla-checker.toml` at the root of your
   repository. It names your checker, the command that runs it and what it
   can check:

   ```toml
   protocol = "0.1"
   name = "my-checker"
   version = "1.0.0"
   command = ["bin/my-checker"]
   capabilities = ["invariant", "deadlock"]
   ```

2. **Read the job folder.** A frontend runs `<command...> check <job-dir>`.
   The folder holds a `request.json`, the TLA+ modules and a `.cfg` file. If
   your checker reads another format, list the format in `inputFormats` of
   the manifest. A frontend that has the format then names its file in the
   `input` field of the request.

3. **Write the result.** Write a `result.json` in the job folder with the
   status `ok`, `violation`, `unknown` or `error`. For each counterexample,
   write a trace in the
   [ITF format](https://apalache-mc.org/docs/adr/015adr-trace.html) and name
   its path in the result:

   ```json
   {
     "protocol": "0.1",
     "status": "violation",
     "violations": [
       { "kind": "invariant", "name": "Inv", "trace": "traces/violation1.itf.json" }
     ],
     "checker": { "name": "my-checker", "version": "1.0.0" }
   }
   ```

4. **Declare your own options.** If your checker has special settings,
   declare each one under `options` in the manifest. A frontend sends the
   values in the `options` field of the request.

5. **Handle signals and time limits.** A frontend stops a checker with `SIGTERM`. Stop the
   search and every process that you started, and write a result with the
   status `unknown` and the reason `interrupted`. When the request has a
   `timeLimit` and the time passes, answer `unknown` with the reason
   `timeout`.

6. **Run the conformance suite.** It tells you what is still missing, as
   [explained below](#run-the-conformance-suite).

## Core concepts

- A **checker** is a command that reads a job folder and writes one result
  file: `<command...> check <job-dir>`.
- A **job folder** holds the TLA+ modules, a TLC configuration file and a
  `request.json` with what a configuration file cannot express. The request
  carries a time limit, the capabilities that the check requires and the
  values of the checker's own options.
- The checker answers with a **`result.json`**. Its status is `ok`,
  `violation`, `unknown` or `error`, and the client never parses what the
  checker prints.
- An `ok` names its **search**, which is `exhaustive`, `bounded`, `sampled` or
  `proof`.
  An `unknown` gives the reason why the search did not finish, like `timeout`.
- Counterexamples are **ITF traces**. A liveness counterexample is a lasso,
  which the `loop` field of the trace marks.
- A **manifest**, `tla-checker.toml`, names the command, the capabilities and
  the options of the checker. It also names one archive for each platform, and
  a client installs a checker from its manifest.
- A client ships its **library modules** with the model so the checker can
  read their definitions in TLA+.

## What is here

| Path | Content |
|---|---|
| [SPEC.md](SPEC.md) | The contract. It is the normative text. |
| [schemas/checker.tsp](schemas/checker.tsp) | The shapes of the manifest, the request and the result, written in [TypeSpec](https://typespec.io). |
| [schemas/checker.schema.json](schemas/checker.schema.json) | The JSON Schema that is generated from `checker.tsp`. |
| [conformance/](conformance) | The conformance suite and its runner. |

## Run the conformance suite

The runner takes the install folder of a checker, meaning the folder that
holds its `tla-checker.toml`. It needs Python 3.11 or later and no other
package.

```
python3 conformance/run.py <install-folder>
```

The runner prints `PASS`, `FAIL` or `SKIP` for every case, and it exits with
status 1 when a case failed. It skips a case that needs a capability that the
manifest lacks. A case that fails on a capability that the manifest lists as
experimental is printed as `EXPERIMENTAL`, and it doesn't fail the run.

| Option | Effect |
|---|---|
| `--case <name>` | Run only this case. You can repeat the option. |
| `--cases <folder>` | Run the cases of this folder instead of the suite's own. A frontend uses it for the cases of its library modules. |
| `--keep` | Keep the job folders and print their paths. |
| `--timeout <seconds>` | Change the time allowed for one run, which is 300 seconds. |

A case is a folder under `conformance/cases/`. It holds the modules, the
configuration file, the `request.json` and an `expected.json`. The runner
compares the result with `expected.json`, but it ignores the statistics and
the choice of counterexample. It checks a trace for what the case states about
it: the format, the variables, the first and last states, the minimum length
and the loop index of a lasso. It does not check that each state is a successor
of the state before it, so a wrong middle state goes unnoticed.

The runner also checks three things in every result. The `checker` of the
result repeats the name and the version of the manifest. An `ok` has a
`search`. Every integer of a trace is a `#bigint`.

The case `time-limit` sends a model that is too large to finish with a
`timeLimit` of 1 second. A checker may ignore `timeLimit`, so the case stays
fair with this rule:

1. The runner waits 11 seconds, which is 10 seconds more than the limit.
2. The runner then stops a checker that still runs, as SPEC.md describes. It
   sends `SIGTERM` and ends every process of the checker 5 seconds later.
3. The case passes when the result is `unknown` with the reason `timeout` or
   `interrupted`.
4. The runner skips the case when the stopped checker left no result.
5. The case fails for any other result.

For example, a checker that honors the limit answers `timeout` after 1 second.
A checker that ignores the limit but handles `SIGTERM` answers `interrupted`
after 11 seconds. Both pass.

## Change the schemas

`schemas/checker.tsp` is the file to read and to edit. It holds one model for
each of the three files, and a model reads like a type declaration:

```typespec
/** The search finished and found no violation. */
model Ok {
  ...ResultCommon;
  status: "ok";
  search: Word;
}
```

The JSON Schema is generated from it, so never edit `checker.schema.json` by
hand. Generating needs Node.js:

```
npm install
npm run schemas
```

Commit both files. People who only run the suite or validate a file need
neither Node.js nor TypeSpec, because the generated schema is in the
repository. The schema holds every type under `$defs`, and the three roots are
`Manifest`, `Request` and `Result`.
