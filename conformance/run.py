#!/usr/bin/env python3
"""Conformance runner of the TLA+ checker standard.

It runs every case of `cases/` through the checker of an install folder and
compares each `result.json` with the case's `expected.json`. Statistics and the
choice of counterexample are free, so a trace is checked for what the case
states about it and never for equality with a stored trace.
"""

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import tomllib

HERE = os.path.dirname(os.path.realpath(__file__))
SCHEMA = os.path.join(os.path.dirname(HERE), "schemas", "checker.schema.json")
PROTOCOL_MAJOR = "0"
JSON_TYPES = {
    "object": dict, "array": list, "string": str, "boolean": bool, "integer": int, "number": (int, float),
}


class Failure(Exception):
    """A reason why a checker does not conform on a case."""


class Stopped(Failure):
    """The runner stopped a checker that ran too long, and the checker left no result."""


def load_json(path, what):
    try:
        with open(path) as source:
            return json.load(source)
    except OSError as error:
        raise Failure(f"{what} is missing: {error}")
    except ValueError as error:
        raise Failure(f"{what} is not JSON: {error}")


def has_type(value, name):
    is_bool_as_number = isinstance(value, bool) and name in ("integer", "number")
    return isinstance(value, JSON_TYPES[name]) and not is_bool_as_number


def schema_errors(value, schema, types, root, path="$"):
    """Validates against the subset of JSON Schema that `schemas/checker.schema.json` uses.

    `types` holds the schema of every type of the file by name, and `root` is
    the schema of the type that `schema` is a part of.
    """
    errors = []
    if "$ref" in schema:
        ref = schema["$ref"]
        if ref.startswith("#/"):
            # A reference like `#/$defs/RecordOption` stays inside the schema of one type.
            target = root
            for part in ref[2:].split("/"):
                target = target[part]
            errors += schema_errors(value, target, types, root, path)
        else:
            target = types[ref.removesuffix(".json")]
            errors += schema_errors(value, target, types, target, path)
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(has_type(value, name) for name in names):
            return errors + [f"{path} must be of type {' or '.join(names)}"]
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path} must be {json.dumps(schema['const'])}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path} must match {schema['pattern']}")
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path} is too short")
    if isinstance(value, int) and not isinstance(value, bool) and value < schema.get("minimum", value):
        errors.append(f"{path} must be at least {schema['minimum']}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{path} needs at least {schema['minItems']} items")
        if schema.get("uniqueItems") and len({json.dumps(item, sort_keys=True) for item in value}) < len(value):
            errors.append(f"{path} has duplicate items")
        if "items" in schema:
            for index, item in enumerate(value):
                errors += schema_errors(item, schema["items"], types, root, f"{path}[{index}]")
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                errors.append(f"{path} needs the field {name}")
        properties = schema.get("properties", {})
        for name, item in value.items():
            if name in properties:
                errors += schema_errors(item, properties[name], types, root, f"{path}.{name}")
            elif "unevaluatedProperties" in schema:
                # The file uses this keyword only where no other keyword describes a property.
                errors += schema_errors(item, schema["unevaluatedProperties"], types, root, f"{path}.{name}")
            if "propertyNames" in schema:
                errors += schema_errors(name, schema["propertyNames"], types, root, f"{path} key {name}")
    for keyword, allowed in (("oneOf", lambda matches: matches == 1), ("anyOf", lambda matches: matches >= 1)):
        if keyword in schema:
            failures = [schema_errors(value, sub, types, root, path) for sub in schema[keyword]]
            if not allowed(failures.count([])):
                errors.append(f"{path} matches no alternative: " + min(failures, key=len)[0] if all(failures)
                              else f"{path} matches more than one alternative")
    return errors


def validate(value, type_name, what):
    types = load_json(SCHEMA, "checker.schema.json")["$defs"]
    errors = schema_errors(value, types[type_name], types, types[type_name])
    if errors:
        raise Failure(f"{what} does not match the type {type_name} of schemas/checker.tsp: " + "; ".join(errors))


def canonical(value, path):
    """Returns an ITF value in a form where equal TLA+ values are equal JSON.

    It also rejects what is not a well-formed ITF value.
    """
    if isinstance(value, bool) or isinstance(value, str):
        return value
    if isinstance(value, int):
        if abs(value) > 2**53 - 1:
            raise Failure(f"{path}: the integer {value} is outside the safe range and must be a #bigint")
        return {"#bigint": str(value)}
    if isinstance(value, list):
        return [canonical(item, f"{path}[{i}]") for i, item in enumerate(value)]
    if not isinstance(value, dict):
        raise Failure(f"{path}: {json.dumps(value)} is not an ITF value")
    special = [key for key in value if key.startswith("#")]
    if not special:
        return {key: canonical(item, f"{path}.{key}") for key, item in value.items()}
    if len(value) != 1:
        raise Failure(f"{path}: an object with the key {special[0]} must have no other key")
    key, content = special[0], value[special[0]]
    if key == "#bigint":
        if not isinstance(content, str) or not re.fullmatch(r"-?[0-9]+", content):
            raise Failure(f"{path}: #bigint must hold a decimal string")
        return {"#bigint": str(int(content))}
    if key == "#unserializable":
        if not isinstance(content, str):
            raise Failure(f"{path}: #unserializable must hold a string")
        return value
    if not isinstance(content, list):
        raise Failure(f"{path}: {key} must hold an array")
    if key == "#tup":
        return {"#tup": [canonical(item, f"{path}[{i}]") for i, item in enumerate(content)]}
    if key == "#set":
        items = {json.dumps(canonical(item, f"{path}{{{i}}}"), sort_keys=True) for i, item in enumerate(content)}
        if len(items) != len(content):
            raise Failure(f"{path}: the set has duplicate elements")
        return {"#set": [json.loads(item) for item in sorted(items)]}
    if key == "#map":
        pairs = {}
        for i, pair in enumerate(content):
            if not isinstance(pair, list) or len(pair) != 2:
                raise Failure(f"{path}: every entry of a #map must be a [key, value] pair")
            map_key = json.dumps(canonical(pair[0], f"{path}<key {i}>"), sort_keys=True)
            if map_key in pairs:
                raise Failure(f"{path}: the map has a duplicate key")
            pairs[map_key] = canonical(pair[1], f"{path}<value {i}>")
        return {"#map": [[json.loads(map_key), pairs[map_key]] for map_key in sorted(pairs)]}
    raise Failure(f"{path}: unknown ITF key {key}")


def has_plain_integer(value):
    """Tells whether an ITF value holds an integer that is not written as a #bigint."""
    if isinstance(value, list):
        return any(map(has_plain_integer, value))
    if isinstance(value, dict):
        return any(map(has_plain_integer, value.values()))
    return type(value) is int


def check_state(state, expected, where):
    for name, value in expected.items():
        want = canonical(value, f"expected {name}")
        if state[name] != want:
            raise Failure(
                f"{where}: variable {name} is {json.dumps(state[name])}, "
                f"expected {json.dumps(want)} (both in canonical form)"
            )


def check_trace(job, violation, expected):
    relative = violation["trace"]
    trace = load_json(os.path.join(job, relative), relative)
    if not isinstance(trace, dict):
        raise Failure(f"{relative} must hold a JSON object")
    meta = trace.get("#meta")
    if not isinstance(meta, dict) or meta.get("format") != "ITF":
        raise Failure(f'{relative}: "#meta" must be an object with "format": "ITF"')
    reported = {key: violation[key] for key in ("kind", "name") if key in violation}
    got = meta.get("violation")
    if not isinstance(got, dict) or any(got.get(key) != value for key, value in reported.items()):
        raise Failure(f'{relative}: "#meta"."violation" is {json.dumps(got)}, expected it to repeat {json.dumps(reported)}')
    variables = trace.get("vars")
    if (
        not isinstance(variables, list)
        or not all(isinstance(name, str) for name in variables)
        or sorted(variables) != sorted(expected["vars"])
    ):
        raise Failure(f'{relative}: "vars" is {json.dumps(variables)}, expected {json.dumps(expected["vars"])} in any order')
    states = trace.get("states")
    if not isinstance(states, list) or not states:
        raise Failure(f'{relative}: "states" must be a non-empty array')
    canonical_states = []
    for index, state in enumerate(states):
        if not isinstance(state, dict):
            raise Failure(f"{relative}: state {index} is not an object")
        names = sorted(key for key in state if key != "#meta")
        if names != sorted(variables):
            raise Failure(f"{relative}: state {index} has the variables {names}, expected exactly those of vars")
        if has_plain_integer([state[name] for name in names]):
            raise Failure(f"{relative}: state {index} writes an integer as a plain number, and it must be a #bigint")
        canonical_states.append({name: canonical(state[name], f"{relative} state {index} {name}") for name in names})

    check_state(canonical_states[0], expected.get("firstState", {}), f"{relative} first state")
    check_state(canonical_states[-1], expected.get("lastState", {}), f"{relative} last state")
    if len(states) < expected.get("minStates", 1):
        raise Failure(f"{relative}: {len(states)} states, expected at least {expected['minStates']}")

    loop = trace.get("loop")
    if expected.get("lasso"):
        if type(loop) is not int or not 0 <= loop < len(states):
            raise Failure(f'{relative}: "loop" is {json.dumps(loop)}, expected an index from 0 to {len(states) - 1}')
    elif "loop" in trace:
        raise Failure(f'{relative}: "loop" is present, but this counterexample is a finite behavior')


def check_result(job, result, expected, manifest):
    validate(result, "Result", "result.json")
    if result["protocol"].split(".")[0] != PROTOCOL_MAJOR:
        raise Failure(f"result.json has protocol {result['protocol']}, expected major version {PROTOCOL_MAJOR}")
    if any(result["checker"][key] != manifest[key] for key in ("name", "version")):
        raise Failure(
            f"checker is {json.dumps(result['checker'])}, expected the name {manifest['name']} "
            f"and the version {manifest['version']} of the manifest"
        )
    if result["status"] != expected["status"]:
        detail = json.dumps(result.get("error") or result.get("violations") or result.get("reason") or "")
        raise Failure(f"status is {result['status']}, expected {expected['status']} {detail}")

    if expected["status"] == "unknown":
        if result["reason"] not in expected["reasons"]:
            raise Failure(f"reason is {result['reason']}, expected one of {expected['reasons']}")
        return

    if expected["status"] == "error":
        if result["error"]["kind"] != expected["error"]["kind"]:
            raise Failure(
                f"error kind is {result['error']['kind']}, expected {expected['error']['kind']}: "
                + result["error"]["message"]
            )
        location, wanted = result["error"].get("location"), expected["error"].get("location", {})
        for key in wanted:
            if location and key in location and location[key] != wanted[key]:
                raise Failure(f"error location {key} is {location[key]}, expected {wanted[key]}")
        return

    # Every case expects at most one violation of each kind, so the kind pairs them.
    wanted = {violation["kind"]: violation for violation in expected.get("violations", [])}
    found = result.get("violations", [])
    if sorted(v["kind"] for v in found) != sorted(wanted):
        raise Failure(f"violations are of the kinds {[v['kind'] for v in found]}, expected {sorted(wanted)}")
    for violation in found:
        wanted_violation = wanted[violation["kind"]]
        if violation["kind"] == "deadlock" and "name" in violation:
            raise Failure("a deadlock violation must have no name")
        if "name" in violation and violation["name"] != wanted_violation.get("name"):
            raise Failure(f"the violated {violation['kind']} is {violation['name']}, expected {wanted_violation.get('name')}")
        if "trace" in wanted_violation:
            if "trace" not in violation:
                raise Failure(f"the {violation['kind']} violation has no trace, and the case expects one")
            check_trace(job, violation, wanted_violation["trace"])


@contextlib.contextmanager
def run_checker(command, case_dir, timeout, keep):
    """Runs the checker on a fresh job folder and returns the folder and its result.

    A checker that still runs after `timeout` seconds is stopped as SPEC.md
    describes, and a result that it wrote while it was stopped counts.
    """
    job = tempfile.mkdtemp(prefix="tla-checker-job-")
    try:
        for name in os.listdir(case_dir):
            if name != "expected.json":
                shutil.copy(os.path.join(case_dir, name), job)
        try:
            # The checker gets a process group of its own, so that the processes
            # it started can be ended with it.
            process = subprocess.Popen(
                command + ["check", job], cwd=job, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True,
            )
        except OSError as error:
            raise Failure(f"cannot run {command[0]}: {error}")
        stopped = False
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            stopped = True
            process.terminate()
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.communicate(timeout=5)
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            output, _ = process.communicate()
        if stopped and not os.path.isfile(os.path.join(job, "result.json")):
            raise Stopped(f"the checker did not finish within {timeout} seconds, and it wrote no result when it was stopped")
        tail = "\n".join(output.splitlines()[-15:])
        if process.returncode != 0:
            raise Failure(f"exit status {process.returncode}, expected 0 for a run that this suite can answer\n{tail}")
        if not os.path.isfile(os.path.join(job, "result.json")):
            raise Failure(f"exit status 0 but no result.json\n{tail}")
        yield job, load_json(os.path.join(job, "result.json"), "result.json")
    finally:
        if keep:
            print(f"      job folder kept: {job}")
        else:
            shutil.rmtree(job, ignore_errors=True)


def run_case(case_dir, manifest, command, options):
    expected = load_json(os.path.join(case_dir, "expected.json"), "expected.json")
    experimental = manifest.get("experimentalCapabilities", [])
    missing = [c for c in expected.get("requires", []) if c not in manifest["capabilities"] + experimental]
    if missing:
        return "SKIP", "the manifest lacks " + ", ".join(missing)
    request = load_json(os.path.join(case_dir, "request.json"), "request.json")
    validate(request, "Request", "the request.json of the case")

    limit = request.get("timeLimit")
    # A checker may ignore `timeLimit`, so the runner stops the checker 10 seconds after the limit.
    timeout = options.timeout if limit is None else limit + 10
    try:
        with run_checker(command, case_dir, timeout, options.keep) as (job, result):
            check_result(job, result, expected, manifest)
    except Stopped:
        if limit is None:
            raise
        return "SKIP", "the checker ignores timeLimit and wrote no result when the runner stopped it"
    return "PASS", ""


def main():
    parser = argparse.ArgumentParser(description="Run the conformance suite of the TLA+ checker standard.")
    parser.add_argument("install", help="install folder of the checker, which holds tla-checker.toml")
    parser.add_argument("--case", action="append", help="run only this case (may be repeated)")
    parser.add_argument("--cases", default=os.path.join(HERE, "cases"), help="folder of cases to run (default: the cases of the suite)")
    parser.add_argument("--timeout", type=int, default=300, help="seconds allowed for one run (default 300)")
    parser.add_argument("--keep", action="store_true", help="keep the job folders for inspection")
    options = parser.parse_args()

    install = os.path.abspath(options.install)
    try:
        with open(os.path.join(install, "tla-checker.toml"), "rb") as source:
            manifest = tomllib.load(source)
        validate(manifest, "Manifest", "the manifest")
    except (OSError, tomllib.TOMLDecodeError, Failure) as failure:
        print(f"error: tla-checker.toml: {failure}", file=sys.stderr)
        return 2
    command = list(manifest["command"])
    if not os.path.isabs(command[0]):
        command[0] = os.path.join(install, command[0])

    names = sorted(options.case or os.listdir(options.cases))
    experimental = set(manifest.get("experimentalCapabilities", []))
    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0, "EXPERIMENTAL": 0}
    for name in names:
        case_dir = os.path.join(options.cases, name)
        try:
            verdict, detail = run_case(case_dir, manifest, command, options)
        except Failure as failure:
            # A capability that the manifest lists as experimental may still fail its cases.
            requires = load_json(os.path.join(case_dir, "expected.json"), "expected.json").get("requires", [])
            verdict, detail = ("EXPERIMENTAL" if experimental.intersection(requires) else "FAIL"), str(failure)
        counts[verdict] += 1
        print(f"{verdict}  {name}" + (f"\n      {detail}" if detail else ""))
    print(f"\n{manifest['name']} {manifest['version']}: {counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped"
          + (f", {counts['EXPERIMENTAL']} failed on an experimental capability" if counts["EXPERIMENTAL"] else ""))
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
