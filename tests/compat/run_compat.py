#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Reusable toolkit-candidate compatibility harness (issue #43).

Feeds an EXPLICITLY SUPPLIED candidate toolkit — a container image reference
(`--candidate-container`), a Python wheel bin directory (`--candidate-cli-dir`)
or a Rust-native CLI bin directory (`--candidate-rust-cli`) — through the
workflow contracts this repository actually uses: the real command lines and
channel/output names of FAIRBIOHEADERS_COMBINE, FAIRBIOHEADERS_VERIFY,
FAIRBIOHEADERS_CONVERT, FHR_STRIP and FHR_VERIFY_LINKS. Every case is also
run against the accepted repository-owned baseline container
(`quay.io/biocontainers/fair-bioheaders:0.13.1--pyhdfd78af_0`, the lane #50
promoted). A candidate PASSES when every case's observable behaviour —
per-task `.command.sh`, `.exitcode`, emitted file names and FULL FILE BYTES,
plus the runner exit — is byte-identical to the baseline AND the
case-internal ground-truth invariants hold in both lanes. The single accepted
exception is FORWARD-ONLY: the `pathedge` verify-links report moving from the
recorded 0.13.1 wording digest to the recorded 0.14.x digest (the toolkit's
folded `not checked` line, owner-accepted in the PR #53 review on #43), and
only while the baseline lane is that 0.13.1 container — it must be deleted at
the repository-owned repin. See PATHEDGE_REPORT_PRE_014 below.

Pinned defaults are NOT touched: container overrides exist only in throwaway
configs inside temporary run directories; `modules/`, `nextflow.config` and
the lane pins are read-only inputs.

Integrity discipline (a completed process is not proof): the verify case
requires the literal "Checksum verified." report line; the tamper case
requires run failure plus the checksum-failure marker; verify-links
mismatch must fail and an unchecked-parent run must show "not checked"
and NO verified/ emission; the filename-edge case asserts no injection
marker file is ever created.

The Rust lane: no native `bioheaders`-compatible Rust CLI artifact exists
(the Rust core ships libraries and a static archive only — a static library
is never treated as an executable). Without a supplied, executable
`--candidate-rust-cli` directory, the lane is recorded NOT_RUN with exactly
that prerequisite.

Standard library only; run from the repository root. See
tests/compat/README.md.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Entry points the case set actually invokes (COMBINE/VERIFY/CONVERT/
# VERIFY_LINKS -> bioheaders; STRIP -> fhr-fasta-strip). A candidate CLI
# directory must supply ALL of them as executable files; nothing may be
# silently resolved from the host PATH.
REQUIRED_ENTRYPOINTS = ("bioheaders", "fhr-fasta-strip")
BASELINE_CONTAINER = "quay.io/biocontainers/fair-bioheaders:0.13.1--pyhdfd78af_0"
# Accepted verify-links wording delta for `pathedge` (issue #43). The
# parent-file reason was folded into the derivedFrom[0] line by
# fair-bioheaders 0.14.0 (published 0.14.0, the 0.14.1 candidate and the
# 0.14.1 + engine 0.5.0 pair all produce the second digest; Python and Rust
# backends identical). The #43 owner accepted the 0.14 form in the
# adamjohnwright review of PR #53 (2026-12-06); no owner acceptance existed
# before that review. The exception is FORWARD-ONLY (an older candidate
# wording fails), applies ONLY while the baseline lane is the accepted 0.13.1
# container, and every other byte still compares identically. DELETE these
# constants and the lanes_match branch in the repository-owned repin PR
# (repin steps recorded on #43).
PATHEDGE_REPORT_PRE_014 = "a95e3fe8b2d30538da779aba107265769c3e5cc410b70bf58771020e794e55d2"
PATHEDGE_REPORT_POST_014 = "63e7bc7d809cb0fb7fa1e6386dd4e03347aa175291ef6a900a6de0ffaec1a7ac"
PATHEDGE_PARENT_NAME = "we ird';$(touch PWNED).fhr.fasta"
PROCESSES = ("FAIRBIOHEADERS_COMBINE", "FAIRBIOHEADERS_VERIFY", "FAIRBIOHEADERS_CONVERT",
             "FHR_STRIP", "FHR_VERIFY_LINKS")

INCLUDES = "\n".join([
    "include { FAIRBIOHEADERS_COMBINE } from '" + str(ROOT / 'modules/nf-core/fairbioheaders/combine/main') + "'",
    "include { FAIRBIOHEADERS_VERIFY } from '" + str(ROOT / 'modules/nf-core/fairbioheaders/verify/main') + "'",
    "include { FAIRBIOHEADERS_CONVERT } from '" + str(ROOT / 'modules/nf-core/fairbioheaders/convert/main') + "'",
    "include { FHR_STRIP } from '" + str(ROOT / 'modules/local/strip/main') + "'",
    "include { FHR_VERIFY_LINKS } from '" + str(ROOT / 'modules/local/verify_links/main') + "'",
])

BODIES = {
    "roundtrip": """
workflow {
    FAIRBIOHEADERS_COMBINE(Channel.of(tuple([id: 'compatcase'], file(params.metadata, checkIfExists: true), file(params.sequence, checkIfExists: true))))
    FAIRBIOHEADERS_VERIFY(FAIRBIOHEADERS_COMBINE.out.sequence.map { m, f -> tuple(m, f) })
    FHR_STRIP(FAIRBIOHEADERS_COMBINE.out.sequence.map { m, f -> tuple(m, f, 'fasta') })
}
""",
    "tamper": """
workflow {
    FAIRBIOHEADERS_VERIFY(Channel.of(tuple([id: 'tampered'], file(params.sequence, checkIfExists: true))))
}
""",
    "convert": """
include { FAIRBIOHEADERS_CONVERT as FHC_CONVERT2 } from '<<ROOT>>/modules/nf-core/fairbioheaders/convert/main'
workflow {
    FAIRBIOHEADERS_CONVERT(Channel.of(tuple([id: 'compatcase'], file(params.metadata, checkIfExists: true))), 'yaml')
    FHC_CONVERT2(FAIRBIOHEADERS_CONVERT.out.metadata.map { m, f -> tuple([id: 'compatcase2'], f) }, 'html')
}
""",
    "links": """
workflow {
    FHR_VERIFY_LINKS(Channel.of(tuple([id: 'links'], file(params.child, checkIfExists: true), file(params.parent, checkIfExists: true))))
}
""",
    "links-mismatch": """
workflow {
    FHR_VERIFY_LINKS(Channel.of(tuple([id: 'linksmismatch'], file(params.child, checkIfExists: true), file(params.parent, checkIfExists: true))))
}
""",
    # parent recorded by the child but NOT supplied: the run completes, so the
    # harness must still see "not checked" and no verified/ emission.
    "links-unchecked": """
workflow {
    FHR_VERIFY_LINKS(Channel.of(tuple([id: 'linksunchecked'], file(params.child, checkIfExists: true), [])))
}
""",
    "malformed": """
workflow {
    FAIRBIOHEADERS_COMBINE(Channel.of(tuple([id: 'bad'], file(params.metadata, checkIfExists: true), file(params.sequence, checkIfExists: true))))
}
""",
    "pathedge": """
workflow {
    FHR_VERIFY_LINKS(Channel.of(tuple([id: 'pathedge'], file(params.child, checkIfExists: true), file(params.parent, checkIfExists: true))))
}
""",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _clean(err_path: Path) -> str:
    if not err_path.exists():
        return ""
    keep = [l for l in err_path.read_text().splitlines()
            if "The requested image\'s platform" not in l]
    return re.sub(r"\b[0-9a-f]{2}/[0-9a-f]{5,}\b", "<TASKHASH>", "\n".join(keep))


def task_dirs(rundir: Path):
    work = rundir / "work"
    if not work.is_dir():
        return []
    return sorted(p for p in work.glob("*/*") if p.is_dir() and (p / ".command.sh").exists())


def observe(rundir: Path) -> dict:
    tasks = []
    for t in task_dirs(rundir):
        entry = {
            "command_sh": (t / ".command.sh").read_text().replace(str(rundir), "<RUN>"),
            "exitcode": (t / ".exitcode").read_text().strip() if (t / ".exitcode").exists() else None,
            "files": {f.name: sha256(f) for f in sorted(t.iterdir()) if f.is_file() and not f.name.startswith(".")},
        }
        tasks.append(entry)
    # Sort by normalised command so lanes pair tasks by behaviour, not by
    # Nextflow's per-session cache directory names.
    tasks.sort(key=lambda e: (e["command_sh"], e["exitcode"] or ""))
    published = {}
    out = rundir / "published"
    if out.is_dir():
        for f in sorted(out.rglob("*")):
            if f.is_file():
                published[str(f.relative_to(out))] = sha256(f)
    return {"tasks": tasks, "published": published}


def resolve_nextflow(command: str) -> str:
    # Resolve on the launch environment, before task-only PATH isolation.
    launcher = shutil.which(command)
    if not launcher:
        raise SystemExit(f"Nextflow launcher is not executable or not on PATH: {command}")
    return str(Path(launcher).absolute())


def task_path(cli_dir) -> str:
    return os.pathsep.join((str(Path(cli_dir).resolve()), "/usr/bin", "/bin"))


def groovy_string(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n").replace("\r", "\\r") + "'"


def run_case(rundir: Path, case: str, params: dict, container, cli_dir, nextflow: str) -> dict:
    rundir.mkdir(parents=True, exist_ok=True)
    script = rundir / "case.nf"
    script.write_text("nextflow.enable.dsl = 2\n" + INCLUDES + BODIES[case].replace("<<ROOT>>", str(ROOT)))
    cfg = rundir / "compat.config"
    lines = ["nextflow.enable.dsl = 2"]
    if container:
        for proc in PROCESSES:
            lines.append(f"process {{ withName: {proc} {{ container = '{container}' }} }}")
    if cli_dir:
        # Nextflow's env scope applies to tasks, not the launcher/JVM.
        # Keep host runtime discovery intact while constraining toolkit calls.
        lines.append(f"env.PATH = {groovy_string(task_path(cli_dir))}")
    cfg.write_text("\n".join(lines) + "\n")
    argv = [resolve_nextflow(nextflow), "run", str(script), "-ansi-log", "false", "-c", str(cfg),
            "-w", str(rundir / "work"), "--outdir", str(rundir / "published")]
    if container:
        argv += ["-profile", "docker"]
    for k, v in params.items():
        argv += [f"--{k}", str(v)]
    env = dict(os.environ)
    env.setdefault("NXF_ANSI_LOG", "false")
    proc = subprocess.run(argv, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    obs = observe(rundir)
    obs["returncode"] = proc.returncode
    # Nextflow prints per-task cache hashes (session/workdir dependent); they are
    # execution identity noise, not workflow behaviour — normalise them away.
    obs["stdout"] = re.sub(r"\b[0-9a-f]{2}/[0-9a-f]{5,}\b", "<TASKHASH>",
                           proc.stdout.replace(str(rundir), "<RUN>"))
    # per-task stderr for marker assertions; docker's platform-emulation
    # warning appears only on first start and JVM agent-race WARN lines are
    # scheduler noise — both stripped from compared text.
    obs["task_stderr"] = [_clean(t / ".command.err") for t in task_dirs(rundir)]
    return obs


def invariants(case: str, obs: dict, rundir: Path) -> list:
    bad = []
    texts = " ".join(obs["task_stderr"]) + " " + obs["stdout"]

    def files_named(pattern):
        return [f for f in rundir.rglob(pattern) if f.is_file()]

    if case == "roundtrip":
        reps = files_named("compatcase.verify.txt")
        if not reps or "Checksum verified" not in reps[0].read_text():
            bad.append("verify report missing or without 'Checksum verified.'")
        stripped = files_named("compatcase.stripped.fasta")
        original = (ROOT / "examples/genome.fasta").read_bytes()
        if not stripped or stripped[0].read_bytes() != original:
            bad.append("strip output is not byte-identical to the original input bytes")
    elif case == "tamper":
        if obs["returncode"] == 0:
            bad.append("tampered payload must fail the run")
        if "Checksum verification failed" not in texts:
            bad.append("missing 'Checksum verification failed' integrity marker")
    elif case == "convert":
        yamlf = files_named("compatcase_converted.yaml")
        htmlf = files_named("compatcase2_converted.html")
        if not yamlf or not yamlf[0].read_text().startswith("schema:"):
            bad.append("yaml conversion missing schema line")
        if not htmlf or "itemscope" not in htmlf[0].read_text():
            bad.append("html conversion missing microdata item scope")
    elif case == "links":
        rep = files_named("links.verify-links.txt")
        if not rep or "matched" not in rep[0].read_text():
            bad.append("matching parent did not produce a matched report")
        if not [d for d in rundir.rglob("verified") if d.is_dir()]:
            bad.append("matched run omitted the verified output")
    elif case == "links-mismatch":
        if obs["returncode"] == 0:
            bad.append("mismatching parent must fail (default ext.fail_on_mismatch)")
        rep = files_named("linksmismatch.verify-links.txt")
        if not rep or "not matched" not in rep[0].read_text():
            bad.append("mismatch verdict missing from report")
    elif case == "links-unchecked":
        rep = files_named("linksunchecked.verify-links.txt")
        if not rep or "not checked" not in rep[0].read_text():
            bad.append("unchecked parent did not surface 'not checked'")
        if [d for d in rundir.rglob("verified") if d.is_dir()]:
            bad.append("verified was emitted although a parent was unchecked")
    elif case == "malformed":
        if obs["returncode"] == 0:
            bad.append("malformed metadata must fail the run")
        if (rundir / "published").exists() and any((rundir / "published").iterdir()):
            bad.append("outputs published despite malformed metadata")
    elif case == "pathedge":
        if any(p.name == "PWNED" for p in rundir.rglob("*")):
            bad.append("injection marker created by filename handling")
        if [d for d in rundir.rglob("verified") if d.is_dir()]:
            bad.append("verified was emitted although the parent was not checked")
        rep = files_named("pathedge.verify-links.txt")
        if not rep:
            bad.append("verify-links report missing")
        else:
            text = rep[0].read_text(errors="replace")
            if f"parents/{PATHEDGE_PARENT_NAME}" not in text:
                bad.append("staged parent path not echoed verbatim in the report")
            if ": not checked (" not in text:
                bad.append("unchecked parent did not surface ': not checked ('")
    return bad


def _without_pathedge_report(gate: dict):
    """(gate view with the report digests removed, ordered report digests)."""
    view = json.loads(json.dumps(gate))
    reports = []
    for task in view.get("tasks", ()):
        reports.append(task.get("files", {}).pop("pathedge.verify-links.txt", None))
    return view, reports


def pathedge_generation_delta_ok(baseline: dict, candidate: dict) -> bool:
    """True only for the forward step 0.13.1 wording -> 0.14.x wording, with
    every other observed byte identical (issue #43, PR #53 review)."""
    base_rest, base_reports = _without_pathedge_report(baseline)
    cand_rest, cand_reports = _without_pathedge_report(candidate)
    return (base_rest == cand_rest
            and base_reports == [PATHEDGE_REPORT_PRE_014]
            and cand_reports == [PATHEDGE_REPORT_POST_014])


def lanes_match(case: str, baseline: dict, candidate: dict, *,
                pathedge_generation_live: bool = False) -> bool:
    """One case's parity across lanes, extracted from the run loop so it can
    be unit-tested without containers (PR #53 review).

    Byte-identity always passes. The single accepted difference is the
    `pathedge` report moving FORWARD between the two recorded digests, and
    only while the baseline lane is the accepted 0.13.1 container; the
    exception expires at the repository-owned repin. The reverse step and any
    unknown digest fail.
    """
    if baseline == candidate:
        return True
    if case == "pathedge" and pathedge_generation_live:
        return pathedge_generation_delta_ok(baseline, candidate)
    return False


def identity(container, cli_dir, kind) -> dict:
    ident = {"kind": kind, "architecture": platform.machine(), "host": platform.platform(), "observed_at": now()}
    if container:
        ident["container_ref"] = container
        try:
            out = subprocess.run(["docker", "image", "inspect", container,
                                  "--format", "{{.Id}}\t{{index .RepoDigests 0}}\t{{.Architecture}}"],
                                 capture_output=True, text=True, timeout=180)
            if out.returncode == 0:
                iid, digest, arch = out.stdout.strip().split("\t")
                ident.update({"image_id": iid, "image_digest": digest, "image_arch": arch})
            else:
                ident["inspect_error"] = out.stderr.strip()[:200]
        except Exception as error:  # noqa: BLE001 identity is observational
            ident["inspect_error"] = str(error)[:200]
        ver = subprocess.run(["docker", "run", "--rm", container, "bioheaders", "--version"],
                             capture_output=True, text=True, timeout=600)
        ident["toolkit_version"] = (ver.stdout + ver.stderr).strip()[:120]
    if cli_dir:
        ident["entrypoint_sha256"] = {}
        for e in REQUIRED_ENTRYPOINTS:
            f = Path(cli_dir) / e
            if not f.is_file():
                raise SystemExit(f"internal error: entry point vanished after preflight: {f}")
            ident["entrypoint_sha256"][e] = sha256(f)
        bio = Path(cli_dir) / "bioheaders"
        ident["cli_path"] = str(bio)
        ver = subprocess.run([str(bio), "--version"], capture_output=True, text=True, timeout=120)
        if ver.returncode != 0:
            raise SystemExit(f"candidate `bioheaders --version` failed: {ver.stderr[:160]}")
        ident["toolkit_version"] = (ver.stdout + ver.stderr).strip()[:120]
        if kind == "rust-cli":
            ident["core_abi"] = "not exposed by the CLI surface; recorded, never assumed"
    return ident


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baseline-container", default=BASELINE_CONTAINER)
    ap.add_argument("--candidate-container")
    ap.add_argument("--candidate-cli-dir")
    ap.add_argument("--candidate-rust-cli")
    ap.add_argument("--candidate-label", default="candidate")
    ap.add_argument("--nextflow", default="nextflow")
    ap.add_argument("--outdir", required=True, type=Path)
    ap.add_argument("--self-check", action="store_true", help="baseline lane only (CI smoke mode)")
    args = ap.parse_args()

    # Review finding 1 (PR #51): exactly one candidate, or explicit
    # --self-check. No silent baseline-only success, no precedence between
    # candidate flags.
    supplied = [name for name, val in (
        ("--candidate-container", args.candidate_container),
        ("--candidate-cli-dir", args.candidate_cli_dir),
        ("--candidate-rust-cli", args.candidate_rust_cli),
    ) if val]
    if args.self_check and supplied:
        ap.error("--self-check runs the baseline lane only and cannot be combined with a candidate " + ", ".join(supplied))
    if not args.self_check and not supplied:
        ap.error("no candidate supplied: pass exactly one of --candidate-container / --candidate-cli-dir / "
                 "--candidate-rust-cli, or run --self-check for the baseline-only mode")
    if len(supplied) > 1:
        ap.error("candidate selections are mutually exclusive, got: " + ", ".join(supplied))

    # Review finding 2: preflight candidate executables BEFORE any run; a
    # missing or partial directory must abort, never fall back to host tools.
    if args.candidate_cli_dir or args.candidate_rust_cli:
        cli = Path(args.candidate_cli_dir or args.candidate_rust_cli)
        if not cli.is_dir():
            ap.error(f"candidate directory does not exist: {cli}")
        missing = [e for e in REQUIRED_ENTRYPOINTS if not (cli / e).is_file()]
        nonexec = [e for e in REQUIRED_ENTRYPOINTS
                   if (cli / e).is_file() and not os.access(cli / e, os.X_OK)]
        if missing or nonexec:
            ap.error("candidate directory must contain every entry point the modules invoke "
                     f"{list(REQUIRED_ENTRYPOINTS)}; missing: {missing or '-'}, not executable: {nonexec or '-'} "
                     f"(refusing to fall back to host PATH)")

    args.nextflow = resolve_nextflow(args.nextflow)

    args.outdir.mkdir(parents=True, exist_ok=True)
    workroot = Path(tempfile.mkdtemp(prefix="nfcand-", dir=str(args.outdir)))
    metadata = ROOT / "examples/metadata.json"
    sequence = ROOT / "examples/genome.fasta"
    chain = ROOT / "tests/fixtures/fhp/chain"

    # Tamper AFTER combine: flip one payload byte of the immutable published
    # five-type FHR fixture (its checksum is pinned in provenance.json).
    base = (ROOT / "tests/fixtures/five-types/fhr.fasta").read_bytes()
    data = bytearray(base)
    i = len(data) - 2
    while chr(data[i]) not in "ACGTacgt":
        i -= 1
    data[i] = ord("T") if data[i] not in (ord("T"), ord("t")) else ord("A")
    tampered = workroot / "tampered.fhr.fasta"
    tampered.write_bytes(bytes(data))
    malformed = workroot / "malformed.json"
    malformed.write_text("{broken")
    weird = workroot / PATHEDGE_PARENT_NAME
    shutil.copyfile(ROOT / "examples/genome.fasta", weird)

    cases = [
        ("roundtrip", {"metadata": metadata, "sequence": sequence}, False),
        ("tamper", {"sequence": tampered}, True),
        ("convert", {"metadata": metadata}, False),
        ("links", {"child": chain / "protein.fhp.faa", "parent": chain / "annotation.fhgff3.gff3"}, False),
        ("links-mismatch", {"child": chain / "protein.fhp.faa", "parent": chain / "other-annotation.fhgff3.gff3"}, True),
        ("links-unchecked", {"child": chain / "protein.fhp.faa"}, False),
        ("malformed", {"metadata": malformed, "sequence": sequence}, True),
        ("pathedge", {"child": chain / "protein.fhp.faa", "parent": weird}, None),
    ]

    lanes = [("baseline", args.baseline_container, None)]
    if not args.self_check:
        if args.candidate_container:
            lanes.append(("candidate", args.candidate_container, None))
        elif args.candidate_cli_dir:
            lanes.append(("candidate", None, args.candidate_cli_dir))
        elif args.candidate_rust_cli:
            lanes.append(("candidate", None, args.candidate_rust_cli))

    results, failures = {}, []
    for lane, container, cli in lanes:
        results[lane] = {}
        for case, params, expect_fail in cases:
            rundir = workroot / lane / case
            obs = run_case(rundir, case, params, container, cli, args.nextflow)
            problems = invariants(case, obs, rundir)
            if expect_fail is False and obs["returncode"] != 0:
                problems.append(f"expected pass, runner rc={obs['returncode']}")
            if expect_fail is True and obs["returncode"] == 0:
                problems.append("expected failing run got success")
            gate = {"returncode": obs["returncode"], "tasks": obs["tasks"],
                    "published": obs["published"], "task_stderr": obs["task_stderr"]}
            results[lane][case] = {"problems": problems, "gate": gate,
                                   "evidence_stdout": obs["stdout"][:4000]}
            if problems:
                failures.append(f"{lane}/{case}: " + "; ".join(problems))

    if "candidate" in results:
        # The pathedge generation exception applies only while the baseline
        # lane really is the accepted 0.13.1 container (PR #53 review); a
        # repinned baseline must compare byte for byte.
        generation_live = lanes[0][1] == BASELINE_CONTAINER
        for case, _, _ in cases:
            if not lanes_match(case, results["baseline"][case]["gate"],
                               results["candidate"][case]["gate"],
                               pathedge_generation_live=generation_live):
                failures.append(f"candidate/{case}: observable behaviour differs from the accepted baseline")

    if args.candidate_rust_cli:
        # Preflight above already proved the directory usable or aborted; the
        # rust candidate lane therefore ran as `candidate`.
        rust = {"status": "RUN", "path": str(Path(args.candidate_rust_cli).resolve()),
                "note": "executed as the candidate lane against the same case set"}
    else:
        rust = {"status": "NOT_RUN",
                "prerequisite": ("--candidate-rust-cli BIN-DIR with a native Rust `bioheaders` executable: no such "
                                 "artifact is published or built today (Tools #210 container measurements; the "
                                 "crates.io plan #210 lists the CLI as future work). libfhcore.a is a static "
                                 "archive, NOT an executable, and is never treated as one")}

    cand_ident = {"status": "NOT_RUN", "reason": "no candidate supplied (self-check mode)"}
    if not args.self_check and len(lanes) > 1:
        _, cc, ccli = lanes[1]
        kind = "container" if cc else ("rust-cli" if args.candidate_rust_cli else "python-cli")
        cand_ident = identity(cc, ccli, kind)
        cand_ident["label"] = args.candidate_label

    receipt = {
        "harness": "tests/compat/run_compat.py v1",
        "issue": "FAIR-bioHeaders/FAIR-bioHeaders-Nextflow#43",
        "generated": now(),
        "nextflow_command": args.nextflow,
        "baseline_identity": identity(args.baseline_container, None, "container"),
        "candidate_identity": cand_ident,
        "rust_cli_lane": rust,
        "case_results": {lane: {c: v["problems"] for c, v in r.items()} for lane, r in results.items()},
        "pinned_defaults_note": ("supported pins untouched: overrides live only in throwaway configs under "
                                 "temporary run dirs; the upstream 0.9.0 Wave lane and all 29 pinned upstream "
                                 "files are read-only inputs"),
        "full_gates_file": "compat-gates.json",
    }
    (args.outdir / "compat-gates.json").write_text(json.dumps(results, indent=2))
    (args.outdir / "compat-receipt.json").write_text(json.dumps(receipt, indent=2))
    shutil.rmtree(workroot, ignore_errors=True)
    print(json.dumps({"ok": not failures, "failures": failures,
                      "receipt": str(args.outdir / "compat-receipt.json")}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
