#!/usr/bin/env bash
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

# verify.sh — build and ACCEPTANCE-EXECUTE the minimal Alpine Nextflow
# launcher candidate (issue #43; Tools #210 container matrix). One command
# reproduces every claim on the machine running it:
#
#   1. builds the shared core candidate from FAIR-bioHeaders-Tools at the
#      exact revision pinned below (never a floating base);
#   2. builds the launcher image on that core for EACH supported Nextflow
#      baseline, with a mandatory exact dist checksum;
#   3. records exact runtime identities (java/bash/apk/nextflow/core
#      provenance) and measures image sizes (unpacked, gzipped `docker save`,
#      layer count);
#   4. proves the executor boundary: docker CLI client present in the image,
#      engine NOT bundled, engine usable only through an explicitly mounted
#      socket whose reported version equals the host engine's;
#   5. executes the repository's real compatibility controls (byte
#      preservation `roundtrip`, failure propagation `tamper`/`malformed`/
#      `links-mismatch`, injection `pathedge`, …) THROUGH the launcher as the
#      Nextflow launcher, on both baselines;
#   6. runs the example workflow from the workflow files BAKED INTO THE IMAGE
#      (positive: the published attachment preserves the input payload bytes
#      exactly; negative: malformed metadata and a flipped payload byte each
#      propagate a non-zero exit through the launcher and publish nothing).
#
# Nothing is pushed, published, released or deployed. Requires: docker with a
# reachable engine, python3, git. Bash 3.2 compatible (macOS default).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO"

# ------------------------------------------------------------ pinned inputs
TOOLS_REPO_URL='https://github.com/FAIR-bioHeaders/FAIR-bioHeaders-Tools.git'
# Exact FAIR-bioHeaders-Tools revision whose container/Dockerfile defines the
# shared core candidate (Alpine 3.22 digest-pinned runtime, libfhcore.a +
# header + licenses + PROVENANCE). Tags can move; a commit cannot.
TOOLS_REVISION='30fadde2359b3942ae7ddc46f21241e61560412f'
# Supported Nextflow baselines (ci.yml nf-test matrix), each with the sha256
# of its release `nextflow-<v>-dist` capsule asset. 26.04.6 equals the
# existing CI pin (ci.yml NXF_DIST_SHA256); 26.10.4 was measured on
# 2026-12-04 from the GitHub release asset.
BASELINE_VERSIONS='26.04.6 26.10.4'
sha_for() {
  case "$1" in
    26.04.6) echo 182a63c74074e2dc7956ffa3c8cd59de952ed2c44394e21faf5e1736b945444c ;;
    26.10.4) echo 2cbda6e7fdbbb1e7a413973eff549653f566ba6bb7bdfbb58eb78d0f831fdec4 ;;
    *) return 1 ;;
  esac
}

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DIRTY=''
# Dirty-check scope: the files that actually enter the image or the controls.
# Receipts/CHANGELOG written after a run must not retroactively mark it dirty.
[ -n "$(git status --porcelain -- environment modules subworkflows workflows main.nf nextflow.config modules.json .gitignore)" ] && DIRTY='+dirty'
LAUNCHER_REVISION="$(git rev-parse HEAD)$DIRTY"
WORK="$REPO/.launcher-verify/$STAMP"
mkdir -p "$WORK"
: "${FHR_DOCKER_SOCKET:=/var/run/docker.sock}"
[ -S "$FHR_DOCKER_SOCKET" ] || { echo "docker socket not found at $FHR_DOCKER_SOCKET (set FHR_DOCKER_SOCKET)" >&2; exit 1; }
CORE_TAG="fair-bioheaders-core:tools-$(printf '%s' "$TOOLS_REVISION" | cut -c1-7)"

log() { printf '[verify] %s\n' "$*"; }
die() { printf '[verify] FAIL: %s\n' "$*" >&2; exit 1; }
run() { log "\$ $*"; "$@" 2>&1 | tee -a "$WORK/commands.log"; }

command -v docker >/dev/null || die 'docker CLI required on the caller'
docker info >/dev/null 2>&1 || die 'a reachable docker ENGINE is required on the caller (the launcher image deliberately does not bundle one)'
command -v python3 >/dev/null || die 'python3 required (receipt + compat harness)'
ENGINE_SERVER="$(docker info --format '{{.ServerVersion}}')"

# --------------------------------------------------- 1. core candidate image
TOOLS_CTX="$WORK/tools"
log "building shared core at $TOOLS_REVISION"
run git init -q "$TOOLS_CTX"
(
  cd "$TOOLS_CTX"
  git remote add origin "$TOOLS_REPO_URL"
  git fetch -q --depth 1 origin "$TOOLS_REVISION"
  git checkout -q FETCH_HEAD
  test "$(git rev-parse HEAD)" = "$TOOLS_REVISION"
) || die 'tools revision pin mismatch'
# Same clean context as the Tools-owned build-and-verify.sh: a git archive of
# the exact Rust-owned inputs (the repository's root .dockerignore belongs to
# the Python image build and would exclude the crate tree).
CTX="$WORK/core-ctx"
mkdir -p "$CTX"
( cd "$TOOLS_CTX" && git archive "$TOOLS_REVISION" Cargo.toml Cargo.lock rust-toolchain.toml LICENSE crates | tar xf - -C "$CTX" )
test -f "$CTX/crates/fair-bioheaders-tools-capi/container/notices/THIRD-PARTY-LICENSES.yaml" || die 'core context incomplete'
run docker build -q --target candidate \
  -t "$CORE_TAG" \
  --build-arg CORE_REVISION="$TOOLS_REVISION" \
  -f "$CTX/crates/fair-bioheaders-tools-capi/container/Dockerfile" "$CTX"
CORE_ID="$(docker image inspect -f '{{.Id}}' "$CORE_TAG")"
docker image inspect -f '{{.Size}}' "$CORE_TAG" > "$WORK/core-size"
docker run --rm "$CORE_TAG" cat /usr/local/share/doc/libfhcore/PROVENANCE > "$WORK/core-provenance"
log "core candidate $CORE_TAG id=$CORE_ID"

# ------------------------------------- 2/3. launcher builds, identities, sizes
for V in $BASELINE_VERSIONS; do
  SHA="$(sha_for "$V")"
  IMG_TAG="fhr-nf-launcher:${V}-tools-$(printf '%s' "$TOOLS_REVISION" | cut -c1-7)"
  log "building launcher for Nextflow $V"
  run docker build -q -t "$IMG_TAG" \
    --build-arg CORE_IMAGE="$CORE_TAG" \
    --build-arg NEXTFLOW_VERSION="$V" \
    --build-arg NEXTFLOW_DIST_SHA256="$SHA" \
    --build-arg CORE_REVISION="$TOOLS_REVISION" \
    --build-arg LAUNCHER_REVISION="$LAUNCHER_REVISION" \
    -f environment/launcher/Dockerfile "$REPO"
  NFVER="$(docker run --rm "$IMG_TAG" nextflow -version 2>&1 | grep -m1 -oE '[0-9]+\.[0-9]+\.[0-9]+')"
  [ "$NFVER" = "$V" ] || die "launcher $V reports nextflow '$NFVER'"
  docker run --rm "$IMG_TAG" sh -c 'java -version 2>&1 | head -1' > "$WORK/java-$V"
  docker run --rm "$IMG_TAG" awk '/^P:/{p=substr($0,3)} /^V:/{if (p=="bash"||p=="openjdk21-jre-headless"||p=="procps-ng"||p=="docker-cli") printf "%s=%s ", p, substr($0,3)}' /lib/apk/db/installed > "$WORK/apk-$V"
  docker run --rm "$IMG_TAG" cat /usr/local/share/doc/launcher/PROVENANCE > "$WORK/provenance-$V"
  SIZE="$(docker image inspect -f '{{.Size}}' "$IMG_TAG")"
  LAYERS="$(docker image inspect -f '{{len .RootFS.Layers}}' "$IMG_TAG")"
  COMP="$(docker save "$IMG_TAG" | gzip -9 -c | wc -c | tr -d ' ')"
  python3 - "$V" "$SHA" "$IMG_TAG" "$WORK/id-$V.json" "$WORK/java-$V" "$WORK/apk-$V" <<'PY'
import json, subprocess, sys
v, sha, tag, out, javaf, apkf = sys.argv[1:7]
ins = lambda f: subprocess.run(['docker','image','inspect','-f',f,tag],capture_output=True,text=True,check=True).stdout.strip()
json.dump({
 'nextflow_version': v, 'dist_sha256': sha, 'image_tag': tag, 'image_id': ins('{{.Id}}'),
 'java': open(javaf).read().strip(), 'apk_packages': open(apkf).read().strip(),
 'unpacked_bytes': int(ins('{{.Size}}')),
}, open(out,'w'), indent=1)
PY
  printf '%s %s %s\n' "$SIZE" "$COMP" "$LAYERS" > "$WORK/size-$V"
  log "$V: $((SIZE/1000000)).$((SIZE/100000%10)) MB unpacked, $((COMP/1000000)).$((COMP/100000%10)) MB gzipped, $LAYERS layers"
done

# ------------------------------------------------------- 4. executor boundary
V0="$(printf '%s\n' "$BASELINE_VERSIONS" | cut -d' ' -f1)"
IMG0="fhr-nf-launcher:${V0}-tools-$(printf '%s' "$TOOLS_REVISION" | cut -c1-7)"
docker run --rm "$IMG0" docker --version > "$WORK/docker-client" || die 'docker CLI missing from the launcher image'
docker run --rm "$IMG0" sh -c '! command -v dockerd && ! command -v containerd' || die 'a container engine runtime must NOT ship in the launcher'
SOCK_OK="$(docker run --rm -v "$FHR_DOCKER_SOCKET:/var/run/docker.sock" "$IMG0" docker -H unix:///var/run/docker.sock version -f '{{.Server.Version}}')" || die 'engine not reachable through a mounted socket'
[ "$SOCK_OK" = "$ENGINE_SERVER" ] || die "engine identity via socket: '$SOCK_OK' != host '$ENGINE_SERVER'"
# and WITHOUT the mount the same image cannot see any engine (explicit, measured):
docker run --rm "$IMG0" docker version >/dev/null 2>&1 && die 'launcher must not reach an engine without an explicitly mounted socket' || true
log "executor boundary ok: client $(cat "$WORK/docker-client"), engine $ENGINE_SERVER only via mounted socket"

# Capsule update checks can drop files in the caller's cwd; keep the repo clean.
find "$REPO" "$WORK" -name "version?current=*" -type f -delete 2>/dev/null || true

# ------------------------------- 5. real controls via compat harness, per baseline
for V in $BASELINE_VERSIONS; do
  IMG_TAG="fhr-nf-launcher:${V}-tools-$(printf '%s' "$TOOLS_REVISION" | cut -c1-7)"
  OUT="$WORK/compat-$V"
  log "compat self-check THROUGH the launcher container (Nextflow $V)"
  if ! FHR_LAUNCHER_IMAGE="$IMG_TAG" \
       FHR_LAUNCHER_MOUNTS="$REPO
$WORK" \
       FHR_DOCKER_SOCKET="$FHR_DOCKER_SOCKET" \
       python3 tests/compat/run_compat.py --self-check --nextflow "$REPO/environment/launcher/nextflow-shim.sh" --outdir "$OUT" \
       > "$WORK/compat-$V.log" 2>&1; then
    tail -40 "$WORK/compat-$V.log"
    die "compat self-check failed through launcher at $V (log kept)"
  fi
  python3 - "$OUT/compat-receipt.json" "$V" <<'PY' || die "compat receipt gate failed"
import json, sys
r = json.load(open(sys.argv[1]))
lanes = r['case_results']
assert lanes, ('no lanes', sys.argv[2])
names = set()
for lane, cases in lanes.items():
    bad = {c: p for c, p in cases.items() if p}
    assert not bad, (lane, bad)
    names |= set(cases)
assert len(names) >= 8, ('too few cases', sorted(names))
print('  compat cases (all problem-free):', ' '.join(sorted(names)), f'({len(names)})')
PY
done

# ------------------- 6. baked-in workflow files: positive bytes + failure rcs
for V in $BASELINE_VERSIONS; do
  IMG_TAG="fhr-nf-launcher:${V}-tools-$(printf '%s' "$TOOLS_REVISION" | cut -c1-7)"
  RW="$WORK/baked-$V"
  mkdir -p "$RW"
  cp examples/metadata.json "$RW/meta.json"
  log "baked-in example run through the launcher (Nextflow $V)"
  if ! docker run --rm -i -w "$RW" \
      -v "$RW:$RW" -v "$REPO:$REPO" -v "$FHR_DOCKER_SOCKET:/var/run/docker.sock" \
      -e NXF_OFFLINE=true "$IMG_TAG" nextflow run /opt/fair-bioheaders/nextflow/main.nf \
        --metadata "$RW/meta.json" --sequence "$REPO/examples/genome.fasta" \
        --outdir "$RW/published" -profile docker -ansi-log false > "$RW/run.log" 2>&1; then
    tail -30 "$RW/run.log"; die "baked-in positive run failed at $V"
  fi
  python3 - "$RW/published" "$REPO/examples/genome.fasta" "$RW/digests.json" "$V" <<'PY' || die "baked-in byte-preservation gate failed"
import hashlib, json, sys
from pathlib import Path
out, src, dst, v = map(Path, sys.argv[1:5])
files = sorted(p for p in out.rglob('*') if p.is_file())
assert files, f'{v}: nothing published'

def strip_attached(b: bytes) -> bytes:
    """Remove a leading ';~' FHR header block (converter contract: the block
    precedes the first record); return the remaining original bytes."""
    lines = b.splitlines(keepends=True)
    i = 0
    while i < len(lines) and lines[i].startswith(b';~'):
        i += 1
    return b''.join(lines[i:])

hits = [p for p in files if p.suffix == '.fasta' and strip_attached(p.read_bytes()) == src.read_bytes()]
assert hits, (f'{v}: no published attachment restores the COMPLETE input file byte-for-byte after removing the '
              f'leading ;~ header block; files={[str(p) for p in files]}')
json.dump({str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}, open(dst, 'w'), indent=1)
print(f'  {v}: byte-preservation ok ({hits[0].name} strips back to the exact input bytes);',
      ' '.join(sorted(p.name for p in files)))
PY
  # failure control 1: malformed metadata must abort with a parse error, rc!=0.
  printf '{broken' > "$RW/broken.json"
  set +e
  docker run --rm -i -w "$RW" -v "$RW:$RW" -v "$REPO:$REPO" -v "$FHR_DOCKER_SOCKET:/var/run/docker.sock" \
    -e NXF_OFFLINE=true "$IMG_TAG" nextflow run /opt/fair-bioheaders/nextflow/main.nf \
      --metadata "$RW/broken.json" --outdir "$RW/pub-broken" -profile docker -ansi-log false > "$RW/broken.log" 2>&1
  RC=$?
  set -e
  [ "$RC" -ne 0 ] || die "malformed metadata must fail (rc=$RC, $V)"
  grep -q 'Cannot parse metadata JSON' "$RW/broken.log" || { tail -20 "$RW/broken.log"; die "malformed metadata error not surfaced ($V)"; }
  [ -z "$(find "$RW/pub-broken" -type f 2>/dev/null)" ] || die "malformed metadata published outputs ($V)"
  # failure control 2: flip one payload byte of the published attachment; the
  # pinned upstream FAIRBIOHEADERS_VERIFY (baked into the image) must reject
  # it and the non-zero exit must propagate through the launcher.
  python3 - "$RW/published" "$RW/tampered.fasta" <<'PY' || die "tamper fixture creation failed"
import sys
from pathlib import Path
out, dst = map(Path, sys.argv[1:3])
for p in sorted(out.rglob('*.fasta')):
    if p.name.startswith('tampered'):
        continue
    lines = p.read_bytes().splitlines(True)
    body = [i for i, l in enumerate(lines) if l[:1] not in (b'>', b';') and l.strip()]
    if body:
        i = body[0]
        flip = 84 if lines[i][0] == 65 else 65  # A->T, T->A
        lines[i] = bytes([flip]) + lines[i][1:]
        dst.write_bytes(b''.join(lines))
        sys.exit(0)
sys.exit('no fasta with a payload line found')
PY
  printf "%s\n" "nextflow.enable.dsl = 2" \
    "process { withName: FAIRBIOHEADERS_VERIFY { container = 'quay.io/biocontainers/fair-bioheaders:0.13.1--pyhdfd78af_0' } }" \
    > "$RW/overlay.config"
  cat > "$RW/verify.nf" <<'NFEOF'
include { FAIRBIOHEADERS_VERIFY } from '/opt/fair-bioheaders/nextflow/modules/nf-core/fairbioheaders/verify/main'
workflow { FAIRBIOHEADERS_VERIFY(Channel.of(tuple([id:'tampered'], file(params.sequence)))) }
NFEOF
  set +e
  docker run --rm -i -w "$RW" -v "$RW:$RW" -v "$REPO:$REPO" -v "$FHR_DOCKER_SOCKET:/var/run/docker.sock" \
    -e NXF_OFFLINE=true "$IMG_TAG" nextflow run "$RW/verify.nf" \
      --sequence "$RW/tampered.fasta" --outdir "$RW/pub-tampered" -profile docker -c "$REPO/nextflow.config" -c "$RW/overlay.config" -ansi-log false > "$RW/tamper.log" 2>&1
  RC=$?
  set -e
  [ "$RC" -ne 0 ] || { tail -20 "$RW/tamper.log"; die "tampered sequence must fail (rc=0, $V)"; }
  grep -qi checksum "$RW/tamper.log" || { tail -20 "$RW/tamper.log"; die "tamper rejection did not surface a checksum failure ($V)"; }
  [ -z "$(find "$RW/pub-tampered" -type f 2>/dev/null)" ] || die "tampered run published outputs ($V)"
  log "baked-in controls ok at $V (malformed rc!=0; tamper rc=$RC with checksum rejection)"
done

# ------------------------------------------------------------------ receipt
python3 - "$WORK" "$STAMP" "$TOOLS_REVISION" "$CORE_TAG" "$CORE_ID" "$LAUNCHER_REVISION" "$ENGINE_SERVER" "$BASELINE_VERSIONS" <<'PY'
import json, platform, subprocess, sys
from pathlib import Path
work, stamp, trev, ctag, cid, lrev, engine = [str(x) for x in sys.argv[1:8]]
versions = sys.argv[8].split()
work = Path(work)
def sh(cmd): return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
baselines = []
for v in versions:
    idj = json.load(open(work / f'id-{v}.json'))
    sz = (work / f'size-{v}').read_text().split()
    idj['unpacked_bytes'] = int(sz[0]); idj['compressed_save_gzip9_bytes'] = int(sz[1]); idj['layers'] = int(sz[2])
    compat = json.load(open(work / f'compat-{v}' / 'compat-receipt.json'))
    lanes = compat['case_results']
    assert lanes and all(not p for cases in lanes.values() for p in cases.values()), ('compat problems', v)
    names = sorted({c for cases in lanes.values() for c in cases})
    baked = {'published_digests_sha256': json.load(open(work / f'baked-{v}' / 'digests.json')) if (work / f'baked-{v}' / 'digests.json').exists() else None}
    idj.update({'core_provenance': (work / f'provenance-{v}').read_text(),
                'compat': {'all_cases_problem_free': True, 'cases': names},
                'baked_controls': baked})
    baselines.append(idj)
receipt = {
  'kind': 'nextflow-launcher-alpine-candidate',
  'issue': 'FAIR-bioHeaders-Nextflow#43',
  'stamp_utc': stamp,
  'host': {'system': platform.system(), 'machine': platform.machine(), 'docker_server': engine,
           'docker_client': sh(['docker','version','-f','{{.Client.Version}}']),
           'python': platform.python_version()},
  'core': {'repository': 'FAIR-bioHeaders-Tools', 'revision': trev, 'tag': ctag, 'image_id': cid,
           'unpacked_bytes': int((work/'core-size').read_text()), 'provenance': (work/'core-provenance').read_text()},
  'launcher_revision': lrev,
  'executor_boundary': {'client_in_image': (work/'docker-client').read_text(),
                        'engine_bundled': False,
                        'socket_env': 'FHR_DOCKER_SOCKET (default /var/run/docker.sock)',
                        'proof': 'docker version fails without a mounted socket; equals host server version with one'},
  'baselines': baselines,
  'publication': 'none — candidate built and executed locally; no image pushed, no release, no deployment',
}
out = work / 'receipt.json'
json.dump(receipt, open(out, 'w'), indent=1)
print('[verify] RECEIPT', out)
PY
log 'ALL CONTROLS PASSED'
