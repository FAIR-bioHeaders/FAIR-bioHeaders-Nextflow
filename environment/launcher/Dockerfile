# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

# Minimal Alpine NEXTFLOW LAUNCHER candidate for FAIR-bioHeaders-Nextflow
# (issue #43; maintainer container direction 2026-12-01, Tools #210 matrix row
# "FAIR-bioHeaders-Nextflow"). It derives from the digest-pinned shared core
# image and adds ONLY the launcher runtime: supported Java, Bash, Nextflow,
# the executor client, and the repository-owned workflow files.
#
# Deliberate boundaries (never weakened to make a run convenient):
#   * Task-specific dependencies stay in task containers. This image contains
#     no Python, no toolkit and no validator; workflows select their task
#     images exactly as on a bare host (-profile docker / module containers).
#   * Running Nextflow inside Docker does NOT supply a container engine. The
#     image ships the `docker` CLI CLIENT only; the executor requires the
#     caller to mount a reachable, compatible engine (see environment/
#     launcher/README.md "Executor requirements"). No dockerd lives here.
#   * REVIEWABLE CANDIDATE, built from source by verify.sh and CI: nothing is
#     pushed, published, released or deployed by this file.
#
# Pinned inputs (digest/SHA256 is the contract; versions are recorded at
# build time by verify.sh, never assumed):
#   * core base: ARG CORE_IMAGE — the libfhcore candidate image built by the
#     FAIR-bioHeaders-Tools repo at the revision pinned in verify.sh, itself
#     alpine:3.22 digest-pinned (49340b34…e898f) + builder rust:1.100.1-alpine3.22
#     (419cec9d…6ebfb5). An explicit ARG is required; there is no floating default.
#   * Nextflow: exact version + exact sha256 of the release `-dist` asset,
#     both mandatory build ARGs (verified in the fetch stage below).
ARG CORE_IMAGE=fair-bioheaders-core:REPLACE-WITH-BUILT-CANDIDATE
ARG ALPINE=alpine:3.22@sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f

# ------------------------------------------------------- launcher fetch stage
# Downloads and CHECKSUM-VERIFIES the exact Nextflow release asset. Kept in
# its own stage so curl/ca-certs and the download never enter the runtime.
FROM ${ALPINE} AS nfx
ARG NEXTFLOW_VERSION
ARG NEXTFLOW_DIST_SHA256
RUN set -eu; \
    # Mandatory ARGs: a build without the exact version AND its digest fails here.
    test -n "${NEXTFLOW_VERSION}" || { echo "NEXTFLOW_VERSION is mandatory (exact release version, e.g. 26.04.6)" >&2; exit 1; }; \
    test -n "${NEXTFLOW_DIST_SHA256}" || { echo "NEXTFLOW_DIST_SHA256 is mandatory (sha256 of nextflow-<version>-dist)" >&2; exit 1; }; \
    case "${NEXTFLOW_DIST_SHA256}" in *[!0-9a-f]*) echo "NEXTFLOW_DIST_SHA256 must be lowercase hex" >&2; exit 1;; esac; \
    test "${#NEXTFLOW_DIST_SHA256}" -eq 64 || { echo "NEXTFLOW_DIST_SHA256 must be 64 hex chars" >&2; exit 1; }; \
    apk add --no-cache curl ca-certificates; \
    curl -fsSLo /nextflow "https://github.com/nextflow-io/nextflow/releases/download/v${NEXTFLOW_VERSION}/nextflow-${NEXTFLOW_VERSION}-dist"; \
    echo "${NEXTFLOW_DIST_SHA256}  /nextflow" | sha256sum -c -

# --------------------------------------------------------------------- runtime
FROM ${CORE_IMAGE} AS runtime
ARG NEXTFLOW_VERSION
ARG NEXTFLOW_DIST_SHA256
ARG CORE_REVISION=unknown
ARG LAUNCHER_REVISION=unknown
LABEL org.opencontainers.image.title="fair-bioheaders-nextflow-launcher" \
      org.opencontainers.image.description="Nextflow launcher on the shared libfhcore Alpine core: Java 21 + Bash + Nextflow + repository workflow files; task deps stay in task containers" \
      org.opencontainers.image.source="https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Nextflow" \
      org.opencontainers.image.documentation="https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Nextflow/tree/main/environment/launcher" \
      org.opencontainers.image.licenses="MPL-2.0"

# Prove the base actually IS the shared core candidate before adding anything:
# the core's own provenance and installed artifact must exist and be readable.
RUN set -eu; \
    test -f /usr/local/lib/libfhcore.a; \
    test -f /usr/local/share/doc/libfhcore/PROVENANCE; \
    grep -q '^artifact=libfhcore.a' /usr/local/share/doc/libfhcore/PROVENANCE

# Launcher runtime only. Java: the pinned Alpine 3.22 repository's current
# openjdk21 JRE (exact apk version recorded at build time into
# /usr/local/share/doc/launcher/PROVENANCE — never assumed from the tag).
# procps: `ps`, used by Nextflow for task metrics (same reason the task image
# carries it). docker-cli: the executor CLIENT binary; see the header note —
# the engine is an EXTERNAL requirement, never implied by this image.
RUN set -eu; \
    apk add --no-cache bash openjdk21-jre-headless procps docker-cli

COPY --from=nfx /nextflow /usr/local/bin/nextflow

# Repository-owned workflow files, so the launcher can run the published
# entry points without a source checkout. Inputs/outputs are mounted at run
# time; test fixtures and CI-only trees deliberately do NOT enter the image.
COPY main.nf nextflow.config /opt/fair-bioheaders/nextflow/
COPY modules.json /opt/fair-bioheaders/nextflow/modules.json
COPY modules /opt/fair-bioheaders/nextflow/modules
COPY subworkflows /opt/fair-bioheaders/nextflow/subworkflows
COPY workflows /opt/fair-bioheaders/nextflow/workflows
COPY LICENSE /usr/local/share/licenses/launcher/LICENSE

RUN set -eu; \
    chmod 0755 /usr/local/bin/nextflow; \
    # Fail closed inside the image if the shipped launcher does not run on the
    # Java this stage installed (capsule launcher, external JVM: java 21 here).
    nextflow -version 2>&1 | grep -qF "${NEXTFLOW_VERSION}"; \
    mkdir -p /usr/local/share/doc/launcher; \
    { \
      echo "launcher=nextflow ${NEXTFLOW_VERSION} (release -dist asset)"; \
      echo "dist_sha256=${NEXTFLOW_DIST_SHA256}"; \
      echo "launcher_repository=https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Nextflow"; \
      echo "launcher_revision=${LAUNCHER_REVISION}"; \
      echo "core_revision=${CORE_REVISION}"; \
      echo "java=$(java -version 2>&1 | head -1)"; \
      echo "bash_version=${BASH_VERSION:-$(bash -c 'echo $BASH_VERSION')}"; \
      echo "apk=$(awk '/^P:/{p=substr($0,3)} /^V:/{if (p=="bash"||p=="openjdk21-jre-headless"||p=="procps-ng"||p=="docker-cli") printf "%s=%s ", p, substr($0,3)}' /lib/apk/db/installed)"; \
      echo "core_provenance_follows"; \
      sed 's/^/core| /' /usr/local/share/doc/libfhcore/PROVENANCE; \
    } > /usr/local/share/doc/launcher/PROVENANCE; \
    # No task toolkit may be present: the launcher boundary is structural.
    ! command -v bioheaders >/dev/null 2>&1; \
    ! command -v python3 >/dev/null 2>&1; \
    ! command -v dockerd >/dev/null 2>&1

# Nextflow executes task scripts with bash; no ENTRYPOINT is imposed (the
# caller chooses `nextflow run …`). CMD shows the measured identity.
CMD ["nextflow", "-version"]
