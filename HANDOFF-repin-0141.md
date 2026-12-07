# Repository-owned repin 0.13.1 → 0.14.1 — executable handoff (gated solely on artifact availability)

Agent: Qwen3 (nrp/qwen3) | Family: Qwen (Gloria). This branch (`issue43-repin-0141`)
already carries the part that needs no new artifacts: **removal of the PR #53
pathedge generation exception** (constants, `pathedge_generation_delta_ok`,
`_without_pathedge_report`, the `lanes_match` branch, README paragraph; asserted
by `LaneParity` unit tests — `test_candidate_selection.py` green without
docker). Everything below is the full repin and waits on its triggers.

## Triggers (each named; this handoff is blocked ONLY on these)
1. **PyPI `fair-bioheaders==0.14.1` + `fhr==0.14.1`** — tag `v0.14.1` @ `22426e8`
   (David; publisher molikd / backup adamjohnwright; packet Tools-Python #4
   7443140819). Read back registry digests at that time.
2. **bioconda + quay/biocontainers `fair-bioheaders` 0.14.1 artifacts** —
   Lane B's modules pin `bioconda::fair-bioheaders=<repo_version>` and
   `quay.io/biocontainers/fair-bioheaders:…--pyhdfd78af_0` /
   `depot.galaxyproject.org/singularity/…` URIs; those follow the Galaxy
   wrapper `@TOOL_VERSION@` bump in FAIR-bioHeaders-Tools and the tools-iuc /
   bioconda builds (separate gates; no agent proxy publication).
3. **Converter-test source — RESOLVED 2026-12-06 (evidence below; owner ratification pending).**
   Trace of what CI actually consumes at `CONVERTER_COMMIT=531d98ea`
   (= FAIR-bioHeaders-Tools tag `v0.13.1`): `tests/run.py --converter-source`
   → `main.nf` → `FHR_RUN_CONVERTER_TESTS` requires exactly `pyproject.toml`
   (its version must EQUAL the installed `fair-bioheaders`), `pytest.ini`, and
   `tests/` (full pytest suite run via `python -P` against the INSTALLED
   package, with the two `pin_audit`/`pin_currency` git-metadata tests
   deselected, JUnit emitted). That one historical checkout serves TWO
   purposes now owned by different artifacts: (a) the TEST SUITE, which lives
   in FAIR-bioHeaders-Tools-Python since the split; and (b) the WHEEL, whose
   `releases/download/v0.13.1/…` asset URL appears in
   `environment/requirements.in/.txt` — (b) moves to PyPI with the repin,
   (a) moves to Tools-Python.
   **RATIFIED (Adam, 2026-12-07, Tools-Python #4 comment 7468375952):
   repository `FAIR-bioHeaders-Tools-Python`, ref = the `v0.14.1` tag commit
   = `f12e49f4458369006224bc29eb2a9e3105e12e49`** — the pre-tag fixup landed
   as PR #39 (tests now READ the installed version; the holders preflight
   grew to 8 holders and REFUSES hardcoded current/previous versions in
   `tests/` or `scripts/`; CI now runs on `release/**` and was green at this
   head: build 3.10/3.13 + FHT/FHGM conformance). Verified: #39's changed
   files (workflows/docs/scripts/tests) touch NO packaged path — wheel and
   sdist contents are unchanged from the `22426e8` build, so the packet
   hashes remain the readback anchor. 22426e8 as-is is NOT yet suitable: running
   the module's exact invocation against `fhr-nextflow:0.14.1-pair` gave
   4023 collected — 3903 passed, 118 skipped, 2 deselected, **2 failed**, and
   both failures are stale hardcoded version literals in the release commit's
   OWN tests (tests/bioheaders_test.py:136,138 and tests/fhr_test.py:271 still
   assert `0.14.0` while the bump set the package to 0.14.1; the
   `check_release_versions.py` holders list covers 7 files, not these test
   literals). With the three-literal fixup applied, both tests pass
   (executed in-container). The same defect would fail release.yml's
   full-test step AT THE TAG, so the fixup must land on `release/0.14.1`
   BEFORE tagging; the tag then doubles as the converter ref, keeping
   checkout-version == installed-version == 0.14.1.
   Remaining gate for THIS ref: David's tag. The earlier "must be a fixup commit" analysis is now closed by #39.
   Nextflow path changes: ci.yml checkout `repository:`
   FAIR-bioHeaders-Tools → FAIR-bioHeaders-Tools-Python, `CONVERTER_COMMIT` →
   that tag's commit; `modules/local/converter_tests/environment.yml`
   bioconda pin moves with Lane B; no module-code changes otherwise.

## Steps once triggered (all in one reviewed PR; repo pins only)
1. `environment/requirements.in`: replace the v0.13.1 GitHub-release-asset URL
   line with `fair-bioheaders==0.14.1`; regenerate `environment/requirements.txt`
   with the command recorded at its top:
   `uv pip compile environment/requirements.in --universal --python-version 3.13 --generate-hashes -c environment/constraints.txt -o environment/requirements.txt`
   (digests come from the registry automatically; never hand-write hashes).
2. Lane B version set to 0.14.1: `modules/local/{strip,verify_links}/environment.yml`
   bioconda pins + `main.nf` quay/depot URIs; `ci.yml` docs-matrix
   `test "$repo_version" = 0.13.1` → `0.14.1`; the version-consistency greps
   (requirements.in wheel-name and requirements.txt URL form) updated for the
   PyPI `name==version` form; `CONVERTER_COMMIT` per trigger 3; the
   `fair-bioheaders-<v>-py3-none-any.whl` grep adapted to the PyPI pin.
3. Compat harness: `BASELINE_CONTAINER` becomes the accepted
   `quay.io/biocontainers/fair-bioheaders:0.14.1--pyhdfd78af_<n>` image, and
   `tests/compat/README.md` + `compat-harness.yml` baseline references move with
   it. Byte-identity parity is guaranteed again because BOTH lanes emit the
   folded 0.14 wording — which is exactly why this branch deletes the
   generation exception. The 0.13.1 container documentation stays as the
   recorded rollback baseline (docs/receipts/default-0131-artifacts-20261202.json
   remains the historical identity proof; a sibling 0.14.1 artifacts receipt is
   produced the same way before promotion).
4. Run: `python3 -m unittest discover -s tests/compat -p "test_candidate_selection.py"`
   + `python3 tests/compat/run_compat.py --self-check` on native x86_64 CI, and
   the full ci.yml suite; attach the 8/8 pair-bound receipt (the candidate run
   of the merged exception already showed ok:true on 0.14.1-pair; after the
   repin the same command must show ok:true with STRICT equality).

## Untouched by design
- Lane A upstream modules (bioconda 0.9.0, `test "$up_version" = 0.9.0`) —
  upstream pins preserved, exactly as reviewed.
- Everything outside this repository (PyPI/Galaxy/bioconda publication is not
  performed here).
