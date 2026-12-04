# Minimal Alpine Nextflow launcher candidate (issue #43)

Source-only **reviewable candidate** for the repository-owned launcher image
described by the maintainer container direction (2026-12-01; controlling
matrix: [Tools #210](https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools/issues/210#minimal-alpine-containers--maintainer-direction-december-1-2026),
row *FAIR-bioHeaders-Nextflow*). Nothing here pushes, publishes, releases or
deploys an image; the accepted registry destination is unchanged and the
existing Python task image (`environment/Dockerfile`, `fhr-nextflow:0.1.0`)
is untouched.

## What this image is, and what it is not

Derived from the **shared core candidate image** built by FAIR-bioHeaders-Tools
at the exact revision pinned in `verify.sh` (`libfhcore.a` + `fhcore.h` +
licenses + `/usr/local/share/doc/libfhcore/PROVENANCE` on digest-pinned
Alpine 3.22), this launcher adds **only** the launcher runtime:

| Layer | Contents |
| --- | --- |
| base | shared core candidate (digest/image-ID identity recorded in receipts) |
| runtime apk | `bash`, `openjdk21-jre-headless`, `procps` (Nextflow task metrics), `docker-cli` (executor **client**) |
| launcher | `/usr/local/bin/nextflow` — the release `-dist` capsule asset, verified against a mandatory exact SHA256 at build time |
| workflows | `/opt/fair-bioheaders/nextflow/` — repository-owned `main.nf`, `nextflow.config`, `modules/`, `subworkflows/`, `workflows/`, `modules.json` (byte-identical pinned upstream files included, unmodified) |

**Not in this image (structural, asserted at build time):** any task
dependency — no Python, no `bioheaders` toolkit, no validator (task-specific
dependencies stay in task containers selected by the modules), and **no
container engine** (`dockerd`/`containerd` must be absent). The Python task
image and BioContainers remain the task runtimes; the toolkit lanes and
version pins (upstream 0.9.0 lane, repository 0.13.1 lane) are unchanged.

## Executor requirements (explicit, never assumed)

Running Nextflow inside Docker does **not** supply an executor. A caller of
the launcher must provide:

1. **A compatible container engine reachable through an explicitly mounted
   socket** for any `-profile docker` / container-labelled run, e.g.
   `-v /var/run/docker.sock:/var/run/docker.sock`. The image ships the
   `docker` CLI client only. `verify.sh` measures both sides of this
   boundary: the same image sees *no* engine without the mount and reports
   the host's exact server version with it.
2. **Path-consistent bind mounts.** The Nextflow docker executor composes
   `-v <workdir>:<workdir>` arguments from paths it sees; every path that
   appears in the invocation (project directory, inputs, `-w` workdir,
   `--outdir`) must be mounted **at the same absolute path** inside the
   launcher, or task-container mounts will not resolve on the host engine.
3. **The usual Nextflow resource directories** writable inside the launcher
   (work dir, `.nextflow` cache at `$HOME`). The image runs as root; when
   publishing into mounted outputs, that means root-owned files unless the
   executor config maps users (the repository's `docker` profile already
   passes `-u $(id -u):$(id -g)`, evaluated inside the launcher).
4. **A Java 21 runtime is bundled** (apk `openjdk21-jre-headless`, exact
   version recorded in `/usr/local/share/doc/launcher/PROVENANCE`); callers
   need no host JVM. Network access at run time is whatever the workflow
   itself needs (image pulls); the launcher needs no downloads — the pinned
   dist is verified and cached at build time.

`nextflow-shim.sh` wraps these requirements as a host-side `nextflow`
executable (for `tests/compat/run_compat.py --nextflow` and similar
callers); it is test infrastructure and never enters an image.

## Build and acceptance (no pushes)

```bash
bash environment/launcher/verify.sh          # full candidate acceptance
FHR_DOCKER_SOCKET=~/.docker/run/docker.sock bash environment/launcher/verify.sh   # if needed
```

`verify.sh` refuses to proceed without a reachable engine and reproduces
every recorded claim on the machine it runs: core rebuild at the pinned
revision, launcher builds for **both supported baselines** (Nextflow
26.04.6 and 26.10.4, each with its mandatory dist SHA256), exact identity
capture, measured sizes, the executor boundary above, the repository's real
**compatibility controls executed through the launcher**
(`tests/compat/run_compat.py --self-check`: byte-preservation `roundtrip`,
failure propagation `tamper`/`malformed`/`links-mismatch`, injection
`pathedge`, …), and **baked-in workflow-file runs** from `/opt/fair-bioheaders/nextflow`
with independent payload byte-equality plus two negative exit-code controls.
It writes a machine-readable `receipt.json` (under the ignored
`.launcher-verify/`); measured receipts are committed under
`docs/receipts/`.

## Pinning model

* Nextflow dist assets: exact version + exact SHA256, mandatory ARGs; a
  build with either missing or mismatched fails in the fetch stage. The
  supported baseline set is the `ci.yml` nf-test matrix; adding a baseline
  is a reviewed pin change, not an incidental upgrade.
* Core base: a required `CORE_IMAGE` ARG (no floating default; the Docker
  file additionally fails closed unless the base really carries the core's
  libfhcore artifact + PROVENANCE). The core is rebuilt from the exact
  Tools **commit** pinned in `verify.sh` and its local image ID is recorded
  per run; a registry digest pin becomes the contract only under the
  separate, already-deferred image-push authority.
* apk packages install from the pinned Alpine 3.22 repository digest; exact
  resolved versions are measured at build time into the launcher
  PROVENANCE and receipts (recorded, not assumed).

## Size (measured, not aspirational)

See the committed receipt (`docs/receipts/launcher-alpine-*.json`) for
per-baseline unpacked bytes, gzipped `docker save` bytes and layer counts,
with the same measurements regenerated by CI on every pull request touching
this directory. The launcher is large because Java is large: the direction
mandates Java+Nextflow in the launcher while everything removable (toolkit,
validators, interpreters) stays in task images.
