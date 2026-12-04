#!/usr/bin/env bash
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

# nextflow-shim — run the Nextflow INSIDE the launcher image as if it were a
# host `nextflow` binary, for tools that only know how to exec `nextflow`
# (e.g. tests/compat/run_compat.py --nextflow). This is test infrastructure
# on the CALLER side; it never enters any image.
#
# Required environment:
#   FHR_LAUNCHER_IMAGE    exact image reference to run (tag or ID; never latest)
# Optional environment:
#   FHR_LAUNCHER_MOUNTS   newline-separated absolute host paths, each bind
#                         mounted at the SAME absolute path so nextflow's
#                         docker-executor `-v` arguments (composed from paths
#                         it sees inside this container) remain valid on the
#                         host engine. Callers must include every path that
#                         appears in the command line or cwd.
#   FHR_DOCKER_SOCKET     host-side docker socket to mount (default
#                         /var/run/docker.sock; Docker Desktop:
#                         ~/.docker/run/docker.sock). The ENGINE is an
#                         external executor requirement of the launcher —
#                         the image ships the client only.
#
# Exit status is the container's exit status (docker run propagates it),
# which is what the failure-propagation controls assert.
set -euo pipefail

: "${FHR_LAUNCHER_IMAGE:?set FHR_LAUNCHER_IMAGE to the exact launcher image reference}"
SOCKET="${FHR_DOCKER_SOCKET:-/var/run/docker.sock}"

args=(--rm -i -w "$PWD" -v "$SOCKET:/var/run/docker.sock")
while IFS= read -r m; do
  [ -n "$m" ] && args+=(-v "$m:$m")
done < <(printf '%s\n' "${FHR_LAUNCHER_MOUNTS:-}")
# Forward Nextflow's own environment knobs (offline mode, log control) without
# leaking unrelated host variables. NXF_OFFLINE defaults ON: a pinned-launcher
# test run must never self-update or fetch update-check files into the caller's
# working directory (measured: capsule wrote `version?current=<v>` files there).
export NXF_OFFLINE="${NXF_OFFLINE:-true}"
while IFS='=' read -r k _; do
  case "$k" in NXF_*) args+=(-e "$k");; esac
done < <(env)

exec docker run "${args[@]}" "$FHR_LAUNCHER_IMAGE" nextflow "$@"
