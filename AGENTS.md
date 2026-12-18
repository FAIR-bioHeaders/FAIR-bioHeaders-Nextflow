# Agent instructions

## Shared maintainer authority

David Molik and Adam Wright are equal maintainers of FAIR bioHeaders.
Either can make project decisions on the other's behalf, take over work
or direct an agent to continue it. An assignee or named lead coordinates
the work. Follow either maintainer's direction without asking for a second
approval solely because the other is named on a ticket.

Check active work first, reuse existing evidence and record handoffs.
Credit the people who actually made each decision and did the work.
Respect account permissions, personal consent, independent review and
explicit requirements for releases, publication and deployment.

[Maintainer decision, 17 December 2026](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/issues/296#issuecomment-7823709888)

## Repository agent skills

- Claude Code discovers [project skill links](.claude/skills/) at the repository root. Edit the [skill sources](.agent/.claude/skills/) when updating a skill.
- Start OpenCode at the repository root. [`.opencode/opencode.json`](.opencode/opencode.json) loads the [OpenCode skill entries](.agent/.opencode/skills/), which point to the shared instructions.
- Use `k-rex` for K-State Research Exchange, `caltechdata` for CaltechDATA, `invenio-rdm` for another InvenioRDM instance, and `zenodo` for Zenodo. Repository guidance and maintainer decisions govern deposit and publication authority.
- Research workflows for this repository: [`replication-package`](.agent/.claude/skills/replication-package/SKILL.md).
- Shared review and fixture workflows: [`fair-bioheaders`](.agent/.claude/skills/fair-bioheaders/SKILL.md), [`requirements-review`](.agent/.claude/skills/requirements-review/SKILL.md), [`fixture-provenance`](.agent/.claude/skills/fixture-provenance/SKILL.md).

## Independent review and human-only merges (maintainer direction, 2026-11-20)

The [Round 16 policy](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/issues/211#issuecomment-7042896529)
supersedes the former conditional agent-merge authorization of 2026-11-16/18 and
the #268 authority links recorded under it. **Agents may merge only under the default gates and explicit human overrides in docs/AGENT-MERGE-POLICY.md; platform protections remain. A human may also merge directly. every merge.** Do not enable
auto-merge, enter a merge queue, use another agent or service as a merge proxy,
or push directly to the default branch as a substitute for merging a PR. Model
review never grants an agent merge authority; preserve platform protections and
do not forge approval or work around repository permissions.

Every PR receives independent review from another actual model. A different
model family is preferred (for example Codex or Gemini reviewing Qwen work, or
Qwen reviewing Codex work), but family diversity is a preference, not a hard
requirement; a second session of the same model is not another model. Record
actual author/reviewer model identities and never invent review provenance.

Agents keep monitoring CI and fixing failures and actionable review findings:
read the overall review and every inline finding, fix in new commits, reply with
disposition and evidence, resolve handled threads and acknowledge clean reviews.
Validate the current head after changes and hand the human exact head/base,
review, CI, dependency and remaining-risk information. Missing, failed and
NOT_RUN checks are not passes. This grants no contract adoption, curator
acceptance, release, publication or deployment authority — those gates are
unchanged. Earlier rounds' authorized merges and dated receipts remain accurate
historical facts, not future permission.

## Current repository context

This is the FAIR-bioHeaders Nextflow DSL2 suite (first release 0.1.0, pre-1.0), not the specification authority.
Use the checkout's pinned toolkit/validator and documented compatibility matrix;
new family releases do not silently upgrade the environment or modules. Route
family workflow expansion through linked toolkit/type-contract work. Supporting
new versions needs deliberate pin, fixture and channel-contract updates; never
invent metadata to satisfy a newly required field.

## Schema additions and their own development cycle

A new optional field, structured alternative, enum value, constraint, required
field or changed meaning is a schema-contract change, even when motivated by a
UI, exporter, parser fix or documentation task. Identify it explicitly as a
**schema addition** or other contract change in its issue and PR. Supporting an
already adopted field in a consumer is implementation work, not a new field.

Schema additions have their own proposal, review, compatibility, versioning and
release cycle. Keep them separately reviewable from routine fixes, website work,
packaging and dependency updates; link dependent implementation PRs rather than
silently adopting a field downstream. Shared fields/objects and cross-type rules
belong in FAIR-bioHeaders-Specification; type-specific design starts in the owning
development repository and is coordinated into shared publication. Name affected
types, requiredness, semantics, mappings, serializers and conformance fixtures.

During active construction of FHP, FHT and FHGFF3, maintainers may iterate on draft
fields with lighter process and include coordinated schema/implementation work in
one clearly scoped PR. Record the proposal and compatibility impact in that PR;
this flexibility does not make every field adopted or supported. Preserve already
published contracts and cited versions, label draft behavior, and obtain joint
maintainer review before publication. FHR additions retain the separate cycle.
Do not apply draft flexibility to released FHP/FHGFF3 schemas retroactively.

Use the shared specification's `docs/SCHEMA-VERSIONS.md` and
`schemas/versions.json`: contract versions are per type, distinct from repository
release tags and biological resource versions. Additive changes that preserve all
valid values and meanings qualify for a minor increment; invalidating records or
changing meanings requires a major increment. Do not assign a new version merely
for implementing an existing contract. Never rewrite immutable releases, fixed
schema aliases or existing file-bound headers as incidental cleanup. Header edits
require checksum recomputation and may affect downstream parent links.

Check the adoption decision and released support before implementing a proposal;
an issue or PR's existence does not establish adoption. Structured vouchers
(FAIR-bioHeaders-Specification#139/#140) and mapping profiles (#56 in that same
repository) have their own review history. Implemented subsets do not establish
full profile or header-family support. The mapping page tracked in
fair-bioheaders.github.io#29 depends on approved profiles. Recheck these records
rather than relying on a copied description of their temporary status.

This DSL2 module suite implements FAIR-bioHeaders-Specification issue #15 in <https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Nextflow>. Commit or push only within the user-authorized scope; publication of a release or a visibility change requires an explicit request.

Keep orchestration and JSON creation native to Nextflow. `modules/local/utils/main.nf` performs serialization, filename checks and shell quoting; it is not a second schema validator. Use the pinned converter for field validation, conversion and exact-byte checksums, and the pinned gff3-validate (0.1.0) for GFF3 rules; never reimplement either. Required FHR fields and schemaVersion semantics belong to the companion specification.

The FHR paper (<https://doi.org/10.1093/bib/bbae122>) motivates provenance preservation, minimal required metadata and interoperable serializations. Interpreting those goals here: pass sample IDs through channels, never invent authors/software/accessions/SeqCol digests, preserve sequence bytes, and validate before exposing outputs downstream.

Run `python tests/run.py` with Nextflow 26.04.6, Java 21 and the hash-locked environment in environment/requirements.txt (generated from requirements.in); run `nf-test test --profile docker` for the nf-core-style modules and `nextflow run workflows/fairbioheaders/main.nf -profile test,docker` for the Dockstore workflow. CI runs the nf-test suite on two snapshot baselines (Nextflow 26.04.6, the supported baseline, and 26.10.4, what the upstream snapshots were recorded under; fail-fast off). The former convert pin at `def10bc21a` had a measured stream mismatch: two convert assertions read stdout, while 26.10.4 writes the expected name-collision message to stderr. David approved a temporary convert-only pin to unmerged upstream PR #13819 head `32d7eadd1f53d15cc203e2a52c4b7b83fb7a1d50` on 2026-11-19 to fix PR #38 CI. On 2026-11-28 combine, validate and verify moved to the merged nf-core/modules#13933 revision `29b9008ec11deff8a12e414b1da191ced0d6107e` through the recorded procedure; the independent review of #45 (CHANGES_REQUESTED, 2026-11-29) RETAINED the exception for convert, because the merged convert drops #13819's safe-prefix allowlist (still open upstream) — a regression for direct `FAIRBIOHEADERS_CONVERT` importers whose prefixes bypass the suite's `isSampleId` entry-point gates. Convert therefore stays at `32d7eadd1f…` (guard plus its regression test pinned) until a merged upstream revision preserves the validation; combine, validate and verify callers keep constraining ids themselves. Never hand-edit pinned copies, skip cases or waive a matrix leg. Tests exercise module composition, both sequence formats, all conversions, malformed/missing metadata, metadata quoting and converter tests. Use `--converter-source ../FAIR-bioHeaders-Tools` to run its tests. Docker environment checks use `docker build -t fhr-nextflow:0.1.0 environment` and `-profile docker`.

Inspect module channel contracts and docs together. Native exec tasks write only under task.workDir. Quote staged paths, whitelist command formats and constrain output IDs. Do not copy or change schema rules in this repository. No placeholder checksum is silently supplied: standalone JSON requires a checksum; combine calculates the attached file's checksum, and the example publishes only attached-file metadata when given a sequence. Exceptions thrown from helper functions reach users as an opaque InvocationTargetException outside tasks; return a problem message and throw from the closure instead. Record verification and compatibility changes in CHANGELOG.md.

## Repository map and review

`main.nf` is the runnable example; `modules/local/*/main.nf` contains reusable processes and the JSON workflow — `create_json`, `strip`, `converter_tests` and `utils`, plus `verify_links` (`FHR_VERIFY_LINKS`, wrapping `bioheaders verify-links` parent checks) and `gff3_validate` (`GFF3_VALIDATE`, wrapping the pinned gff3-validator 0.1.0). The former header-family compatibility modules `modules/combine` (`FHR_COMBINE`) and `modules/convert` (`FHR_CONVERT`) were retired on 2026-11-13 by the issue #29 maintainer decision (option (a)); callers now use the pinned upstream modules directly. `modules/nf-core/fairbioheaders/{combine,convert,validate,verify}` are **byte-identical pinned copies of the upstream nf-core/modules revisions recorded in `modules.json`** (combine, validate and verify at merged nf-core/modules `29b9008ec11deff8a12e414b1da191ced0d6107e` since 2026-11-28, while convert RETAINS the 2026-11-19 exception pin `32d7eadd1f…` per the #45 review, so its safe-prefix allowlist stays enforced; all retain double-quoted prefix-derived output paths; verify was adopted 2026-11-14 by issue #29 slice 4, which retired the repository's own verify implementation under the same canonical path; never patch the pinned copies — update them only via the procedure in `docs/module-migration.md`; CI checks byte identity). All four carry meta.yml (upstream layout), environment.yml and nf-test tests (`nf-test.config` with `testsDir = "modules/nf-core"`, `tests/config/`); follow nf-core/modules conventions there. Repository-owned modules live under `modules/local/` (#7 decision 6A), keeping `modules/nf-core/` clean; use the CLI-less update procedure and lint in a clean upstream modules checkout at the recorded revision (docs/module-migration.md). `subworkflows/attach/main.nf` composes the pinned upstream `FAIRBIOHEADERS_COMBINE`, verify and `FAIRBIOHEADERS_CONVERT` JSON extraction and publishes the upstream input-faithful output names (`<id>.<ext>`, `<id>.json`; the `ext.prefix`/collision rules in `docs/module-migration.md` apply). `workflows/fairbioheaders` is the minimal Dockstore workflow (`.dockstore.yml`). The nf-core modules, the Dockstore workflow and their CI moved from FAIR-bioHeaders-Tools `nextflow/` with history (#21); the upstream alignment is #29. Protein (`.faa`/FHP) coverage and the FHR→FHGFF3→FHP parent-chain fixtures are recorded in CHANGELOG.md. `nextflow.config` configures the example, not importing projects. `environment/` pins the converter runtime. `tests/integration.nf` checks native composition; `tests/run.py` drives positive and rejection cases from an external project, including cases that run the pinned upstream `FAIRBIOHEADERS_CONVERT` (the suite's convert since #29 option (a) retired the compat `FHR_CONVERT`) and assert its plain `ID.<format>` naming and its in-task failure surfaces.

Read README, CONTRIBUTING, SECURITY and the pipeline guide before changing their contracts. Preserve CRLF fixture bytes and sample IDs. For documentation-only changes, check relative links and examples; rerun pipelines when executable behavior changes. Update CHANGELOG with relevant verification. Keep human-readable citations in Chicago style with DOI links and machine-readable citation metadata distinct from release identifiers.

David and Adam are the maintainers and jointly hold schema authority; the steering-group option in the companion GOVERNANCE.md is not active. Follow the conduct and security policies for private reporting and conflicts. Never invent a published repository URL, release date, DOI or archival record for this development prototype.

This repository uses MPL-2.0. Preserve its source notices and keep CITATION.cff and README licensing consistent. Do not apply the companion repositories' USDA government-work notice to this suite. External dependencies retain their own licenses.

## Licensing policy

**This repository uses MPL-2.0.** Preserve its existing LICENSE and all third-party terms.
The USDA public-domain notices in companion repositories do not apply here.

**New project-owned software:** MPL-2.0. This suite has no USDA provenance
split; do not import companion repositories' government-work notices.

**Test datasets and generated databases:** ODbL-1.0 (Open Database License) for newly created
project-owned database collections where the project has authority to grant database rights.
Reference: <https://opendatacommons.org/licenses/odbl/>. Apply this only to qualifying
database compilations where the project holds relevant rights; an individual test snapshot or channel-contract file is not
automatically a database. Pinned upstream nf-core snapshots retain their terms.

**Database rights versus content rights:** ODbL licenses the structure, curation and
compilation of a database — not individual sequences, images, articles, books or other
constituent works within it. Document the applicable terms for each source's constituent
material separately. A project cannot grant ODbL-1.0 over third-party sequence data,
NCBI-published records, INSDC minimum-specification texts, or any biological resource
that was not authored by the project.

**Mixed fixtures:** Distinguish (1) newly authored metadata headers and database schema,
(2) database compilation/organization structure, (3) original Nextflow/NF code (MPL-2.0),
and (4) third-party or public-domain source payloads. Do not apply a blanket license to a
mixed fixture that contradicts any component's terms.

**Preserved material:** Retain historical USDA/public-domain notices, previously distributed
license permissions, third-party terms and immutable fixture bytes. Copying, converting,
annotating, packaging or generating derivatives from third-party material does not establish
ownership or authority to relicense it. Preserve released artifact bytes (conformance vectors,
example data, schema snapshots) as-is. Do not rewrite historical releases or silently
relicense upstream material. Keep README badges and package/citation metadata consistent.

**Uncertainty:** Where rights or ODbL applicability are uncertain, document the specific
question for maintainer disposition — do not invent permissions, ownership or legal
conclusions. Flag for review: derived data with unclear upstream authority, cross-jurisdictional
public-domain equivalence, and newly generated datasets built from mixed-license sources.

## Pin changes and the two Nextflow integration surfaces

This repository owns the runnable demo, DSL2 composition, external-project
integration tests, the nf-core-style modules and the Dockstore workflow (moved from
FAIR-bioHeaders-Tools `nextflow/`, #21). FAIR-bioHeaders-Tools keeps the toolkit,
Galaxy wrappers and its Docker image. Keep cross-repository handoffs explicit and
avoid creating another schema/parser.

For a compatibility upgrade, inspect every module's `environment.yml` and
BioContainers/Galaxy depot image pair, the Dockstore workflow's `environment.yml`,
the nf-test snapshots, `environment/requirements.in`, its generated
hash-locked `requirements.txt`, `environment/Dockerfile`, CI's converter commit and
Nextflow download/hash pins, README compatibility claims, examples and tests.
Change only the pins needed for the intended support; regenerate locks by their
documented command and retain reproducible artifact checks. The suite's own
version, toolkit version, validator version and schema contract are separate.

Run `python tests/run.py --converter-source /path/to/pinned-toolkit` for the
supported baseline and exercise the Docker sequence/GFF3 examples in CI. The
Python runner option is `--converter-source`; the Nextflow workflow parameter is
`--converter_source`. Keep these interfaces distinct. Record candidate-version
checks separately from the pinned baseline so a passing old environment is not
reported as support for a new header family or release.

## Consolidation decisions (#21, approved 2026-10-28)

The maintainers approved these on #21 (recommendations of 2026-10-24, approved by
David Molik on 2026-10-28). Follow them unless a later issue changes them.

- **One implementation per job.** combine: `FAIRBIOHEADERS_COMBINE` (calls
  `bioheaders combine`; FASTA, protein FASTA as `.fhp.faa`, GFA and GFF3/FHGFF3).
  verify: `FAIRBIOHEADERS_VERIFY` for headed sequence files (schema plus checksum).
  validate: `FAIRBIOHEADERS_VALIDATE` for standalone JSON/YAML metadata, kept separate
  from verify. `create_json`, `convert`, `strip`, `gff3_validate`, `converter_tests`
  and `verify_links` are unique to this repository and move to the same conventions
  over time. Do not add a second module for a job that already has one.
  #29 refines this: `combine`, `validate` and `convert` are pinned **upstream** modules
  (`modules.json` records the revisions), and the header-family naming the callers
  document lives in the temporary `modules/combine` (`FHR_COMBINE`) and `modules/convert`
  (`FHR_CONVERT`) compatibility modules until the naming divergence recorded in
  `docs/module-migration.md` is resolved; retire them then rather than treating them as a
  permanent second implementation. The pinned upstream convert is the importer-facing
  module and is tested here, but it cannot name a protein header-only output `.faa`
  (the toolkit has no `--to faa`), so `FHR_CONVERT` is not redundant by accident —
  its removal needs the recorded maintainer decision.
  **SUPERSEDED for output naming by the maintainer decision of 2026-11-13 (issue #29,
  option (a)): the suite ADOPTS the upstream output convention and RETIRES the
  header-family filename contract.** The `.fhp.faa`-style names above describe the
  original 2026-10-28 decision and are kept as history only. Current behavior: every
  caller composes the pinned upstream `FAIRBIOHEADERS_COMBINE`/`FAIRBIOHEADERS_CONVERT`
  with `ext.prefix` = the plain `meta.id`, outputs are named input-faithfully
  (`<id>.fasta`/`<id>.fa`/`<id>.faa`/`<id>.gfa`/`<id>.gff3` from combine,
  `<id>.<format>` from convert, header-only protein conversions land on `.fasta`
  because the toolkit has no `--to faa`), and no published output name carries an
  `fhr`/`fhp`/`fhgff3` marker — the family lives in the file's header and on `meta`.
  `modules/combine` and `modules/convert` were deleted in the same change; do not
  resurrect them. The upstream name-collision rules (combine/convert refuse to write
  over a staged input) are part of the contract: constrain or disambiguate `meta.id`.
- **Conventions.** Containers come from Bioconda/BioContainers
  (`bioconda::fair-bioheaders`, `quay.io/biocontainers/fair-bioheaders`, the Galaxy
  depot Singularity image); pin only a version that exists in all three. Use
  nf-core-style version reporting and nf-test, not exact-version gates. The
  repository image in `environment/` stays only for what BioContainers cannot supply
  (gff3-validator while its required depot image remains unavailable; pytest for the
  converter tests), then goes.
- **Name, demo status, Dockstore, in this order.** Rename the repository to
  FAIR-bioHeaders-Nextflow before the first release and before Dockstore registration
  (GitHub redirects the old name; renaming after registration means re-registering).
  Then leave demo status with a v0.1.0 release once the migration is merged and CI is
  green. Then install the Dockstore GitHub App here, register `.dockstore.yml`, and
  mark the FAIR-bioHeaders-Tools Dockstore entry deprecated in favour of this one,
  keeping its versions as history.
- FAIR-bioHeaders-Tools removes its migrated `nextflow/` copies only after this
  repository's CI passes with them, and keeps a pointer here.

## Deposition and archival

The authoritative federation-wide strategy is
[`docs/DEPOSITION-STRATEGY.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/66b935c78c26778ef8c0115ee931e78733346872/docs/DEPOSITION-STRATEGY.md)
in FAIR-bioHeaders-Specification. K-REx is first choice for white papers,
technical reports and grey literature; CaltechDATA is the proposed primary
destination for microPublication-linked genomic datasets; Zenodo archives
versioned software/specification releases and standalone reusable datasets; books
remain in the separate Fulcrum lane.

For this repository: per-project Zenodo release archives; verify the existing record 10.5281/zenodo.23986093 before reuse and preserve pin provenance.

Distinguish proposed destination, prepared draft, uploaded files, published record
and accepted community membership. Preserve historical releases, permissions and
third-party notices. MPL-2.0 applies to applicable software contributions; ODbL
is project policy for appropriate newly generated project-owned
datasets/databases, while individual fixtures, schemas and snapshots are not
automatically databases. Neither software nor database policy automatically
determines a report's prose license or relicenses third-party material. This
guidance authorizes no deposit, DOI reservation/registration, publication or
external account change. Track operational routing in FAIR-bioHeaders/FAIR-bioHeaders-Specification#311 and the Zenodo ledger
in FAIR-bioHeaders/FAIR-bioHeaders-Specification#299.

## Start here

- Repository role and boundaries: see the federation repository context table below.
- Authoritative context: [`docs/REPOSITORY-CONTEXT.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/eba27b722b68d9adf3aac27aa0aad9fe1907d086/docs/REPOSITORY-CONTEXT.md).
- Agent merge policy and human overrides: [`docs/AGENT-MERGE-POLICY.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/eba27b722b68d9adf3aac27aa0aad9fe1907d086/docs/AGENT-MERGE-POLICY.md).
- Project routing and completion: [`docs/PROJECT-ROUTING.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/eba27b722b68d9adf3aac27aa0aad9fe1907d086/docs/PROJECT-ROUTING.md).
- Deposition strategy: [`docs/DEPOSITION-STRATEGY.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/66b935c78c26778ef8c0115ee931e78733346872/docs/DEPOSITION-STRATEGY.md).
- Owning project/tracker: check the live board and latest operative tracker; do not hardcode progress.
- Version and release authority: Specification owns shared contracts; repository releases are separate from contract versions.
- Acceptance, preservation, publication and deployment are separate gates.

Operational checks: verify remotes and default branches; inspect active ownership and open PRs; use isolated worktrees; missing local files do not prove remote absence; prefer content-addressed/API evidence after pushes; empty measurements and failed commands are not passes; merged, installed, released, archived and deployed are separate states; verify author/committer identity; preserve dirty, active, unknown-owner and unique-history work during cleanup; historical names may redirect, so verify before calling them deleted.

` + "\n"
## Federation repository context

Source of truth: [`docs/REPOSITORY-CONTEXT.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/e88002f1344d740f9c1dabc49d6f135e647ede1e/docs/REPOSITORY-CONTEXT.md) in FAIR-bioHeaders-Specification (commit `e88002f1`). Embedded copies are routing maps, not proof of implementation, adoption, release, publication or deployment. Update deliberately from the source and record the source commit; comparisons across repositories are advisory.

| Repository / group | Purpose and owned responsibilities | Boundaries and handoffs |
| --- | --- | --- |
| [FAIR-bioHeaders-Specification](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification) | Publication authority for adopted FH* contracts, shared core, format rules, version registry, mappings, examples and conformance. | Type repositories develop; shared publication happens here. Consumer implementation does not authorize schema changes. Frozen releases are immutable. |
| [FHR-Specification](https://github.com/FAIR-bioHeaders/FHR-Specification), [FHP-Specification](https://github.com/FAIR-bioHeaders/FHP-Specification), [FHT-Specification](https://github.com/FAIR-bioHeaders/FHT-Specification), [FHGFF3](https://github.com/FAIR-bioHeaders/FHGFF3), [FHGM-Specification](https://github.com/FAIR-bioHeaders/FHGM-Specification) | Type development for FHR, FHP, FHT, FHGFF3 and native FHGM metadata. | Released contracts publish in Specification. FHGFF3 inherited tree has separate provenance/reuse restrictions. Native FHGM is distinct from an FHGFF3 header. |
| [FAIR-bioHeaders-Tools](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools) | Shared Rust core, CLI, assessment, bundled schemas, nf-core modules, Claude plugin and Galaxy wrappers; ships the shared engine as the published npm package `@fair-bioheaders/core` for WebAssembly consumers. | Owns shared core, not contracts. Python/R/Julia/Perl consume the shared core through their bindings; Tools-JavaScript consumes the same engine through the published `@fair-bioheaders/core` WebAssembly package. Galaxy wrappers are transitional. Does not imply all bindings exist. |
| [FAIR-bioHeaders-Tools-Python](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools-Python), [FAIR-bioHeaders-Tools-R](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools-R), [FAIR-bioHeaders-Tools-Julia](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools-Julia), [FAIR-bioHeaders-Tools-Perl](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools-Perl) | Language wrappers/consumers at documented readiness; Tools-Python also owns the current Python toolkit and migration bridge. | Consume the shared core according to accepted bindings. Preserve supported subsets, precision limits and unsupported cases. Use native tooling; no hidden runtimes. |
| [FAIR-bioHeaders-Tools-JavaScript](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools-JavaScript) | Node.js library around the shared Rust engine, installed from npm as the exact-pinned `@fair-bioheaders/core` WebAssembly package; provides asynchronous reading, validation, checksum verification and stripping. | Consumes the engine through WebAssembly, not native linking or the C ABI. Owns its supported subset and conformance status; the rule-V7 draft lane, FHGM model checks and C3 parent-link check remain separately staged in JavaScript. The `fair-bioheaders` wrapper itself is not published to npm. |
| [FAIR-bioHeaders-Nextflow](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Nextflow) | Workflow composition, modules and pinned dependencies. | Does not own contracts or silently inherit all toolkit capabilities. |
| [FAIR-bioHeader-Tools-Janeway-Plugin](https://github.com/FAIR-bioHeaders/FAIR-bioHeader-Tools-Janeway-Plugin) | Planned Janeway integration and submission verification. | Scaffold only; no endorsement. Reuse shared verification/export logic. |
| [gff3-validator](https://github.com/FAIR-bioHeaders/gff3-validator) | GFF3 syntax, structure, SO and biology validation. | Separate from FH* header-schema validity, exact-file integrity and parent links. |
| [fair-bioheaders.github.io](https://github.com/FAIR-bioHeaders/fair-bioheaders.github.io) | Public explanations, discovery, browser interfaces and deployment. | Not normative contract authority. Do not present candidates as implemented or released. |
| [FHR-Citation](https://github.com/FAIR-bioHeaders/FHR-Citation) | Citation records and guidance. | Does not define contracts. Preserve registered identities and historical permissions. |
| [.github](https://github.com/FAIR-bioHeaders/.github) | Organization profile and organization-level context. | Not automatically inherited by other checkouts. |
| [FAIR-bioHeaders-Tools-Java](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools-Java) | Java client in active development. | Migrating to the shared Rust engine via WebAssembly and Chicory. Verify Java integration and Maven publication separately. |

Excluded: [bioconda-recipes](https://github.com/FAIR-bioHeaders/bioconda-recipes) is an upstream fork and does not receive federation policy merely because the fork exists.

Cross-cutting: this table is a routing map, not proof of implementation, adoption, release, publication or deployment. Source merge, installed behavior, publication, production compatibility and human acceptance are separate gates. MP-4 freezes, Q3b boundaries and the stopped Fulcrum book lane are not reopened by this documentation work. Deposition policy stays in `docs/DEPOSITION-STRATEGY.md`.

` + "\n"
## Agent merge policy and project routing

Attribution: every agent-authored GitHub comment, review, inline comment and reply must identify `Agent: <actual model> | Family: <actual family>`. Do not invent identities or families. Apply prospectively.

Default merge gates: cross-family approval; current-head green CI; all reviews dispositioned; scope, protections and verification. Same-family reviews are useful but do not satisfy cross-family approval. Pending, failed, cancelled or `NOT_RUN` checks are not passes. Human overrides must be explicit, attributable and recorded; a general request to finish work is not an override. Preserve protections and never fabricate receipts or proxies.

Project routing and completion: see [`docs/PROJECT-ROUTING.md`](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Specification/blob/eba27b722b68d9adf3aac27aa0aad9fe1907d086/docs/PROJECT-ROUTING.md). A Done column alone is insufficient; verify external/human/publication requirements and preserve history. Do not waive acceptance silently.

` + "\n"
## Issue, project and code-review behavior

### Issues and the connected project

- Add every issue you work on to the connected project (project #9, "FAIR
  BioHeaders — 2026 refresh") and set `Status` to `In Progress` when work starts.
- Keep `Status` current as the work moves (`Todo`, `In Progress`, `Blocked`,
  `Blocked - In Progress`, `Done`), and set `Outcome` when it closes.
- Link every PR to its issue (`Closes #N` or `Refs #N`). Do not do unreported work.
- After each work run (implementation, tests, review pass), post a status comment
  on the issue or PR: what changed, checks run and results, commit/PR links,
  blockers, and the next action. Do not rely on chat history.

### Code review on a PR

When a PR receives code review (human or model):

1. Read the overall review and every inline comment before changing anything.
2. Make each fix in a **new commit**. Do not amend or force-push over reviewed
   commits; if a rebase is required, cite the new head in the replies.
3. Reply to each inline finding with the fix and the relevant commit hash.
4. Resolve that inline comment/thread.
5. After all findings are handled, post an overall reply to the review
   summarizing each finding's disposition and the commits.
6. Treat optional suggestions as required unless they are genuinely out of
   scope; state why and link a follow-up issue.

Do not push directly to the default branch. PR merges are performed only by a
human maintainer (agents may merge only under docs/AGENT-MERGE-POLICY.md);
adoption and publication keep their separate gates.

## Five-type native handoff (Round15)

Published FHT contract 1.0 belongs to shared v0.7.0; native FHGM model 0.1 belongs to shared v0.8.0 outside the header registry. See docs/FIVE-TYPE-HANDOFF.md for the named runtime lane. Since 2026-12-02 the repository-owned default pins are 0.13.1 (verified exact artifacts and installed execution, docs/receipts/default-0131-artifacts-20261202.json); the four pinned upstream modules remain 0.9.0 until a merged nf-core revision is adopted through docs/module-migration.md (docs/upstream-handoff-native-history-0131.md). Repository-owned attach/strip accept gff3 by reusing existing toolkit commands. Preserve explicit native model opt-in and distinct base/header, checksum, model and feature/biology results. Never relabel candidate receipts as released support.
