# Upstream handoff package — native-history staging + 0.13.1 lane (issue #7)

Prepared and **verified locally only. Nothing in this package has been pushed
to nf-core/modules or submitted upstream; upstream submission requires a
separate explicit authorization.** Upstream owners retain all merge authority.

## Why the split exists

The repository-owned default lane now pins toolkit **0.13.1** (artifact
identity and installed execution:
[`docs/receipts/default-0131-artifacts-20261202.json`](receipts/default-0131-artifacts-20261202.json)).
The four `modules/nf-core/fairbioheaders/*` modules remain **0.9.0**: their
files are byte-verified copies of recorded upstream revisions (29 files at
`29b9008ec1`, convert exception `32d7eadd`), and that lane may only move
through a **merged** nf-core/modules revision re-installed by the recorded
procedure — the CI split guard asserts both facts.

## Handoff item 1 — native-history staging patch (prepared, unsubmitted)

* Repository: nf-core/modules fork checkout, branch `round15/fairbioheaders-native-history`.
* Head commit: `c5ff6fde9355ef1cbf5272192a1f2ae7a2ecf77e` ("Record Linux history snapshots from published 0.13.1"), code commit `d33eec4`, scope commit `1e9003a`.
* Content: stages native FHGM predecessor files through the existing verify tuple; adds `history.nf.test` (4 cases) + `history_inputs.nf`; **original 0.9 four-test golden snapshots unchanged**.
* Applicability re-verified 2026-12-02: `git merge-tree --write-tree` against current `origin/master` exits clean (tree `b09abf2e49e2902b192e871c5e6662db4f280714`, zero conflicts). The only upstream fairbioheaders change since the base (`29b9008e`, convert tests only) is file-disjoint from this patch.
* Runtime evidence: four history tests passed on Linux amd64 against the actual published 0.13.1 runtime (`issue-review/round15a-nextflow-five-type/upstream-history/linux-published-history.log`); original 0.9 baseline four tests passed on Docker (`baseline-docker-basename-fixed.log`); lint `73 pass / 0 fail` with the one pre-existing old-conda-version warning that the version bump in handoff item 2 removes.

## Handoff item 2 — upstream version bump (requires upstream PR)

Bump `bioconda::fair-bioheaders=0.9.0` → `0.13.1` in the four upstream
`fairbioheaders/*/environment.yml` plus the regenerated Wave URIs and
conda-lock files, and record the new snapshots. The 0.13.1 Bioconda record is
live (merged recipe PR 71956; exact `.conda` SHA-256
`e48a4c11ca8d793ccb31e62046913d8488062f67147eb8ededc3f390eb954b43`), so the
"artifacts must exist" precondition in the nf-core contributor guidance is
satisfied. After upstream acceptance, this repository re-vendors through
`docs/module-migration.md`, Lane A of the CI guard moves to the merged
revision, and the split collapses back to a single-version equality check.

## Decision still owned upstream

Whether items 1 and 2 travel as one PR or two (the diff is disjoint:
`verify/` history vs four `environment.yml`/lock/Wave files) is for the
nf-core maintainers; the local commits are split that way already.
