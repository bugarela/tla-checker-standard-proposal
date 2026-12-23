// The shapes of the three files of the TLA+ checker standard.
// SPEC.md is the contract, and it wins where the two disagree.
// `npm run schemas` writes checker.schema.json from this file, so edit this file only.

import "@typespec/json-schema";
using TypeSpec.JsonSchema;

@jsonSchema
namespace TlaChecker;

// ---------------------------------------------------------------- shared

/** A protocol version, like `0.1`. */
@pattern("^[0-9]+\\.[0-9]+$")
scalar ProtocolVersion extends string;

/** A word of the standard, like `invariant` or `state-limit`. The lists of known words grow, so a reader accepts any word. */
@pattern("^[a-z][a-z0-9-]*$")
scalar Word extends string;

/** The name or the version of a checker, like `manyan` or `0.30.1`. */
@pattern("^[A-Za-z0-9][A-Za-z0-9._+-]*$")
scalar Identifier extends string;

@minLength(1)
scalar NonEmpty extends string;

// ------------------------------------------------------ tla-checker.toml

/** The manifest of a checker, as the document that a TOML parser returns. */
model Manifest {
  protocol: ProtocolVersion;
  name: Identifier;
  version: Identifier;

  /** The argv prefix of the checker. A first element that is not absolute is resolved against the install folder. */
  @minItems(1)
  command: NonEmpty[];

  /** Known values: invariant, temporal, fairness, action, deadlock, constraint, symmetry, view, alias, postcondition, workers. A client ignores a value that it does not know. */
  @uniqueItems
  capabilities: Word[];

  /** Capabilities that the checker supports without confidence in its results yet. No value appears in both lists. */
  @uniqueItems
  experimentalCapabilities?: Word[];

  /** The checker whose behavior this checker follows where TLA+ leaves a result open. */
  compatibility?: "tlc" | "apalache";

  /** The options of the checker's own that a request may set, by name. */
  @extension("propertyNames", #{ pattern: "^[a-z0-9-]+$" })
  options?: Record<Option>;

  /** One archive for each platform. A key is `<os>-<arch>`, with os in linux, macos, windows and arch in x86_64, arm64, or it is the word `any`. */
  @extension("propertyNames", #{ pattern: "^((linux|macos|windows)-(x86_64|arm64)|any)$" })
  install?: Record<Archive>;

  /** What the checker needs on the machine and the archive doesn't bring, like "Java 11 or later". Each entry is text for a person. */
  requirements?: NonEmpty[];

  /** The input formats that the checker reads besides TLA+, by the name that the owner of each format chose. */
  @uniqueItems
  inputFormats?: Word[];
}

@oneOf
union Option {
  BooleanOption,
  IntegerOption,
  NumberOption,
  StringOption,
}

model BooleanOption {
  type: "boolean";
  default?: boolean;
  description?: string;
}

model IntegerOption {
  type: "integer";
  default?: integer;
  description?: string;
}

/** An option that may have a fraction, like `0.25`. */
model NumberOption {
  type: "number";
  default?: float64;
  description?: string;
}

model StringOption {
  type: "string";
  default?: string;
  description?: string;

  /** The values that the checker accepts. Without it, any string is a value. */
  @minItems(1)
  choices?: string[];
}

model Archive {
  @pattern("^https://.+\\.(tar\\.gz|tgz|zip)$")
  url: string;

  /** The SHA-256 digest of the archive in lower-case hexadecimal. */
  @pattern("^[0-9a-f]{64}$")
  sha256: string;

  /** The number of leading folders that the client removes from every path of the archive. */
  @minValue(0)
  strip?: integer = 0;
}

// ----------------------------------------------------------- request.json

/** What a client asks a checker to do with the job folder. */
model Request {
  protocol: ProtocolVersion;

  /** Name of the root module. The job folder holds `<module>.tla`. */
  @pattern("^[A-Za-z0-9_]*[A-Za-z][A-Za-z0-9_]*$")
  module: string;

  /** File name of the TLC configuration file in the job folder. The default is `<module>.cfg`. */
  @pattern("^[^/\\\\]+$")
  config?: string;

  /** The file that holds the model in another format. Without it, the model is `<module>.tla`. */
  input?: Input;

  checkDeadlock?: boolean = false;
  workers?: Workers = "auto";

  @minValue(1)
  maxTraces?: integer = 1;

  /** The capabilities that the check needs. A checker answers with an `unsupported` error for one that it does not know. */
  requires?: Word[] = #[];

  /** The number of seconds after which the checker should stop with the status `unknown` and the reason `timeout`. */
  @minValue(1)
  timeLimit?: integer;

  /** Values for the options that the manifest declares, by name. */
  @extension("propertyNames", #{ pattern: "^[a-z0-9-]+$" })
  options?: Record<boolean | float64 | string>;
}

@oneOf
union Workers {
  "auto",
  WorkerCount,
}

@minValue(1)
scalar WorkerCount extends integer;

model Input {
  /** A format that the manifest lists in `inputFormats`. */
  format: Word;

  /** File name of the model in the job folder. */
  @pattern("^[^/\\\\]+$")
  file: string;
}

// ------------------------------------------------------------ result.json

/** What a checker found in the job folder. The `status` decides which other fields the result has. */
@oneOf
union Result {
  Ok,
  Violation,
  Unknown,
  Error,
}

/** The fields that a result has whatever its status is. */
model ResultCommon {
  protocol: ProtocolVersion;

  /** The checker that wrote the result. */
  checker: {
    name: Identifier;
    version: Identifier;
  };

  stats?: Stats;

  warnings?: NonEmpty[];

  /** Data of the checker's own, under a key that is the name of the checker. */
  extensions?: Record<unknown>;
}

/** The search finished and found no violation. */
model Ok {
  ...ResultCommon;
  status: "ok";

  /** Known values: exhaustive, bounded, sampled, proof. A reader takes a value that it does not know as sampled. */
  search: Word;
}

/** The checker found at least one violation. */
model Violation {
  ...ResultCommon;
  status: "violation";

  @minItems(1)
  violations: ViolationEntry[];
}

/** The search stopped before it could give a verdict. */
model Unknown {
  ...ResultCommon;
  status: "unknown";

  /** Known values: timeout, memory, state-limit, interrupted, incomplete. A reason of the checker's own is `<name of the checker>:<name>`. A reader takes a value that it does not know as incomplete. */
  @pattern("^([a-z][a-z0-9-]*|[A-Za-z0-9][A-Za-z0-9._+-]*:.+)$")
  reason: string;

  /** Text for a person about the reason. */
  message?: string;
}

/** The checker could not check the job. */
model Error {
  ...ResultCommon;
  status: "error";
  error: ErrorDetail;
}

model ViolationEntry {
  /** Known values: invariant, temporal, action, deadlock, assumption, postcondition. A reader still reports a violation of a kind that it does not know. */
  kind: Word;

  /** The name of the violated property. A checker leaves it out only when it cannot tell which property failed. */
  name?: NonEmpty;

  /** Path of an ITF file, relative to the job folder. A checker leaves it out only when it has no counterexample to show. */
  @pattern("^traces/[^/\\\\]+\\.itf\\.json$")
  trace?: string;
}

model ErrorDetail {
  /** Known values: parse, config, evaluation, typecheck, unsupported, protocol, internal. A reader takes a value that it does not know as internal. */
  kind: Word;

  message: NonEmpty;

  /** Where the error is. It names a module, or a file of the job folder that is not a module, like the `.cfg` file. */
  location?: {
    module?: NonEmpty;
    file?: NonEmpty;
    @minValue(1) line: integer;
    @minValue(1) column?: integer;
  };

  /** Path of an ITF file that ends in the state where the error happened. */
  @pattern("^traces/[^/\\\\]+\\.itf\\.json$")
  trace?: string;
}

model Stats {
  @minValue(0) distinctStates?: integer;
  @minValue(0) generatedStates?: integer;
  @minValue(0) exploredTransitions?: integer;
  @minValue(0) depth?: integer;
}
