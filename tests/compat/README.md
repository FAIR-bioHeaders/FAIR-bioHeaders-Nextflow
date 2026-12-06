# Toolkit-candidate compatibility harness (`tests/compat/run_compat.py`)

Issue #43 (Rust-backed adoption) reusable acceptance runner. It answers one
question mechanically: **does an explicitly supplied candidate toolkit behave
byte-identically to the accepted repository-owned baseline under the workflow
contracts this suite actually uses?** while leaving every supported pin
untouched.

## What it exercises (real modules, real commands)

Every case runs through the repository's actual Nextflow modules — the
harness overrides the container *only inside throwaway configs under a
temporary run directory*; `modules/`, `nextflow.config` and the lane pins are
read-only inputs:

| case | contract observed |
| --- | --- |
| `roundtrip` | `FAIRBIOHEADERS_COMBINE` → `FAIRBIOHEADERS_VERIFY` → `FHR_STRIP`: verify REPORT must contain the literal `Checksum verified.` (report content, not exit status), and the stripped bytes must be **byte-identical to the original input** (independent ground truth) |
| `tamper` | one payload byte flipped in the immutable published five-type FHR fixture (its digest is pinned in `tests/fixtures/five-types/provenance.json`): run must fail, task must fail, and the checksum-failure marker must be observable |
| `convert` | `FAIRBIOHEADERS_CONVERT` yaml then html chains: schema line, `itemscope` presence, full byte digests |
| `links` / `links-mismatch` / `links-unchecked` | `FHR_VERIFY_LINKS` report content and exit semantics: a matched run emits `verified`; a mismatch must fail by default; a completed run with an unchecked parent must say `not checked` and **omit** `verified` (a completed process is never accepted as an integrity pass) |
| `malformed` | broken JSON metadata: failure propagates, nothing publishes |
| `pathedge` | parent filename containing spaces, an apostrophe and `$(touch PWNED)` through `stageAs: 'parents/*'`: no file named `PWNED` may ever exist in the run tree; the report must echo the full staged `parents/…` path verbatim, surface `: not checked (`, and `verified/` must NOT be emitted |

The behavioural **gate** per case is: runner return code, the per-task
`.command.sh` (exact staged command), `.exitcode`, SHA-256 of every produced
file, published file digests, and normalised per-task stderr. Nextflow cache
hashes, docker platform-emulation warnings and JVM agent-race warnings are
normalised away; everything else must match byte-for-byte between the
baseline lane and the candidate lane — with ONE forward-only, expiring
exception: `pathedge`'s `verify-links` report may move from the recorded
0.13.1 wording digest to the recorded 0.14.x digest (the folded
`not checked` line that fair-bioheaders 0.14.0 introduced; owner-accepted in
the PR #53 review on #43), and only while the baseline lane is the accepted
0.13.1 container. The reverse step, unknown digests, and any other
difference fail. **Delete the exception (`PATHEDGE_REPORT_*` constants and
the `lanes_match` branch) in the repository-owned repin PR**, when both lanes
run ≥0.14 wording and byte-identity holds again.

## Identity recording (observational, never assumed)

The receipt records the candidate kind, container reference + image ID +
repo digest + architecture (via `docker image inspect`), CLI path + SHA-256 +
`--version` output, host and runner versions, and the toolkit version line —
each field either measured or explicitly `null` with a note. Rust core/ABI
handles are recorded as *not exposed by the CLI surface*, never inferred.

## Rust-native CLI lane — currently NOT_RUN

`--candidate-rust-cli BIN-DIR` accepts a directory whose `bioheaders`
(+ `fhr-*-strip`) entry points are a native Rust implementation and runs the
same case set. **No such artifact exists today:** the Rust core ships library
crates plus the `libfhcore` static/shared archives only — a static library is
not an executable and is never treated as one (Tools #210 container
measurements; the crates.io plan lists a native CLI as future work). Without
a supplied executable the receipt records the lane as `NOT_RUN` with exactly
that prerequisite.

## Accepted-baseline evidence (2026-12-02/03, macOS arm64 host, Nextflow
26.04.6, baseline container `quay.io/biocontainers/fair-bioheaders:0.13.1--pyhdfd78af_0`,
digest `6e4b4681…d50edd37`, amd64 under emulation):

- `--self-check`: 8/8 cases green on the accepted repository-owned 0.13.1 baseline.
- same-image candidate control: gates equal (`ok: true`).
- wheel-vs-container cross-packaging candidate (`fair-bioheaders 0.13.1` venv as
  `--candidate-cli-dir`): gates equal — the comparison is packaging-agnostic.
- **red control** (0.9.0 wheel as candidate): `ok: false`, the `tamper` case
  is flagged as behaviourally different — the harness is sensitive to real
  drift, not just noise.

## Candidate selection (PR #51 review round 1)

Exactly one of `--candidate-container`, `--candidate-cli-dir`,
`--candidate-rust-cli` is required — or explicitly `--self-check`, never
both. Conflicting/missing selections abort before any run with a non-zero
exit; baseline-only success exists only in explicit self-check mode.
CLI-family candidate directories are **preflighted**: they must contain
every entry point the cases invoke (`bioheaders`, `fhr-fasta-strip`) as
executable files, each hashed into the receipt; inside candidate tasks
PATH is constrained to `candidate-dir:/usr/bin:/bin`. A candidate missing any
required alias is rejected before work starts, even with host toolkit commands
on PATH (the earlier host-fallback hole).
The Nextflow launcher is resolved to an absolute executable using the host PATH;
its launch environment, including Java/runtime discovery, is preserved. Only
the temporary Nextflow configuration's `env.PATH` restricts candidate tasks.
A positive control checks a launcher/runtime outside the task PATH; CI also runs
it through real Nextflow with a candidate directory containing spaces and an
apostrophe, and host toolkit commands that fail if accidentally selected.
`tests/compat/test_candidate_selection.py` drives these
negative paths as real subprocess calls (no-candidate, conflicting flags,
missing directory, partial directory *with host tools present on PATH*,
non-executable entry points) and runs in CI alongside the self-check.

## Usage

```bash
# CI / baseline-only smoke
python3 tests/compat/run_compat.py --self-check --outdir /tmp/compat

# a candidate container or CLI
python3 tests/compat/run_compat.py \
  --candidate-container <image-ref-or-digest> --candidate-label <name> --outdir /tmp/compat
python3 tests/compat/run_compat.py \
  --candidate-cli-dir <venv>/bin --candidate-label <name> --outdir /tmp/compat
```

Exit 0 = every invariant holds in every lane and the candidate gates equal the
baseline; the JSON receipt (`compat-receipt.json`) plus the full gate/evidence
file (`compat-gates.json`) are written to `--outdir` regardless of outcome.

## Boundaries

This harness does not change pins, does not run the upstream 0.9.0 Wave lane,
does not publish or promote anything, and does not submit the prepared
native-history patch (`docs/upstream-handoff-native-history-0131.md` remains
the unsubmitted handoff). Container lanes need Docker; CLI lanes need a
`python`-compatible entry-point set on PATH; results on a darwin host carry
the documented FIFO-semantics caveat recorded in the issue #7 receipts
(the CI job runs ubuntu-native).
