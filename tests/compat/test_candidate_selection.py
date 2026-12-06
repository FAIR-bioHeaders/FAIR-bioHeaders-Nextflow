#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

"""Candidate selection and positive launcher controls (PR #51 review).

Drives the REAL run_compat.py CLI as a subprocess; every case must fail
BEFORE any Nextflow work starts (validation precedes execution), which the
tests also assert by checking that no receipt/gate files were produced. A
bogus --nextflow path is passed everywhere: reaching it would surface as a
different failure mode than the expected argument/preflight error.
"""

import os
import importlib.util
import shlex
import shutil
from unittest.mock import patch
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parent / "run_compat.py"


def invoke(args, env_extra=None):
    with tempfile.TemporaryDirectory() as td:
        outdir = Path(td) / "out"
        env = dict(os.environ)
        if env_extra:
            env.update(env_extra)
        proc = subprocess.run(
            [sys.executable, str(HARNESS), "--nextflow", "/nonexistent/nextflow",
             "--outdir", str(outdir), *args],
            capture_output=True, text=True, env=env, timeout=120,
        )
        produced = outdir.exists() and any(outdir.iterdir())
        return proc, produced


class CandidateSelection(unittest.TestCase):
    def test_no_candidate_no_self_check_is_rejected(self):
        proc, produced = invoke([])
        self.assertNotEqual(proc.returncode, 0, "baseline-only success without --self-check must be rejected")
        self.assertIn("--self-check", proc.stderr + proc.stdout)
        self.assertFalse(produced, "rejected invocation must not run cases or write receipts")

    def test_multiple_candidates_rejected(self):
        proc, produced = invoke(["--candidate-container", "x:1", "--candidate-cli-dir", "/tmp"])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("mutually exclusive", proc.stderr + proc.stdout)
        self.assertFalse(produced)

    def test_self_check_with_candidate_rejected(self):
        proc, _ = invoke(["--self-check", "--candidate-container", "x:1"])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--self-check", proc.stderr + proc.stdout)

    def test_missing_candidate_directory_rejected(self):
        proc, produced = invoke(["--candidate-cli-dir", "/does-not-exist-xyz"])
        self.assertNotEqual(proc.returncode, 0, "nonexistent candidate dir must abort")
        self.assertIn("does not exist", proc.stderr + proc.stdout)
        self.assertFalse(produced)

    def test_partial_candidate_directory_rejected_even_with_host_tools(self):
        with tempfile.TemporaryDirectory() as td:
            bindir = Path(td) / "bin"
            bindir.mkdir()
            fake = bindir / "bioheaders"
            fake.write_text("#!/bin/sh\nexit 0\n")
            fake.chmod(0o755)
            # A HOST bin with a complete bioheaders+fhr-fasta-strip must not
            # rescue the partial candidate directory.
            hostbin = Path(td) / "host"
            hostbin.mkdir()
            for name in ("bioheaders", "fhr-fasta-strip"):
                f = hostbin / name
                f.write_text("#!/bin/sh\nexit 0\n")
                f.chmod(0o755)
            proc, produced = invoke(["--candidate-cli-dir", str(bindir)],
                                    env_extra={"PATH": f"{hostbin}{os.pathsep}{os.environ['PATH']}"})
            self.assertNotEqual(proc.returncode, 0, "partial candidate dir must abort, never fall back to host PATH")
            self.assertIn("fhr-fasta-strip", proc.stderr + proc.stdout)
            self.assertFalse(produced)

    def test_non_executable_entry_point_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            bindir = Path(td) / "bin"
            bindir.mkdir()
            for name in ("bioheaders", "fhr-fasta-strip"):
                (bindir / name).write_text("not an executable\n")  # no +x bit
            proc, produced = invoke(["--candidate-cli-dir", str(bindir)])
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not executable", proc.stderr + proc.stdout)
            self.assertFalse(produced)

    def test_container_candidate_is_not_executable_preflighted(self):
        # Containers are referenced, not preflighted as files; selection
        # alone must pass validation (we do NOT run Nextflow here: with the
        # bogus launcher the run fails later — never with an argparse error).
        proc, _ = invoke(["--candidate-container", "example.invalid/img:tag"])
        combined = proc.stderr + proc.stdout
        self.assertNotIn("mutually exclusive", combined)
        self.assertNotIn("must contain every entry point", combined)


class CandidateLaunch(unittest.TestCase):
    def test_valid_candidate_launcher_and_runtime_remain_discoverable(self):
        spec = importlib.util.spec_from_file_location("compat", HARNESS)
        compat = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(compat)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            candidate = root / "candidate tools' with spaces"
            hostbin = root / "host-runtime"
            candidate.mkdir()
            hostbin.mkdir()
            for name in compat.REQUIRED_ENTRYPOINTS:
                tool = candidate / name
                tool.write_text("#!/bin/sh\nprintf 'candidate-" + name + "\\n'\n")
                tool.chmod(0o755)
                host = hostbin / name
                host.write_text("#!/bin/sh\nexit 99\n")
                host.chmod(0o755)
            runtime = hostbin / "launcher-runtime-control"
            runtime.write_text("#!/bin/sh\nprintf 'runtime executed\\n'\n")
            runtime.chmod(0o755)
            launcher = hostbin / "nextflow"
            integration = os.environ.get("COMPAT_NEXTFLOW_INTEGRATION") == "1"
            real_nextflow = shutil.which("nextflow") if integration else None
            if integration:
                self.assertIsNotNone(real_nextflow, "integration mode requires real Nextflow")
                launcher.write_text("#!/bin/sh\nset -eu\nlauncher-runtime-control\nexec " +
                                    shlex.quote(real_nextflow) + ' "$@"\n')
            else:
                # Controlled transport probe only; the CI integration leg below
                # executes the real Nextflow task environment.
                launcher.write_text("#!/bin/sh\nset -eu\nlauncher-runtime-control\n")
            launcher.chmod(0o755)
            compat.BODIES["launcher-probe"] = r'''
process CANDIDATE_LAUNCH_PROBE {
    output:
    path 'tool-resolution.txt'
    script:
    """
    bioheaders > tool-resolution.txt
    fhr-fasta-strip >> tool-resolution.txt
    """
}
workflow { CANDIDATE_LAUNCH_PROBE() }
'''
            with patch.dict(os.environ, {"PATH": str(hostbin) + os.pathsep + os.environ['PATH']}):
                obs = compat.run_case(root / "run", "launcher-probe", {}, None, candidate, "nextflow")
            self.assertEqual(obs['returncode'], 0, obs['stdout'])
            self.assertIn('runtime executed', obs['stdout'])
            cfg = (root / 'run' / 'compat.config').read_text()
            self.assertIn('env.PATH = ', cfg)
            self.assertNotIn(str(hostbin), cfg)
            if integration:
                outputs = list((root / 'run' / 'work').rglob('tool-resolution.txt'))
                self.assertTrue(outputs, obs['stdout'])
                self.assertTrue(all(f.read_text() == 'candidate-bioheaders\ncandidate-fhr-fasta-strip\n'
                                    for f in outputs))



class PathedgeGenerationException(unittest.TestCase):
    """The #43 owner-accepted, FORWARD-ONLY pathedge wording exception
    (adamjohnwright review, 2026-12-06): exactly 0.13.1 digest -> 0.14.x
    digest, everything else byte-identical, and only while the baseline lane
    is the accepted 0.13.1 container. Reverse, unknown and expired fail."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("compat_gen", HARNESS)
        cls.compat = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.compat)

    def gate(self, report_digest, published="PUB"):
        return {"returncode": 0,
                "tasks": [{"command_sh": "x", "exitcode": "0",
                           "files": {"pathedge.verify-links.txt": report_digest}}],
                "published": {published: "D"}, "task_stderr": ""}

    def test_forward_generation_passes(self):
        c = self.compat
        self.assertTrue(c.lanes_match(
            "pathedge", self.gate(c.PATHEDGE_REPORT_PRE_014),
            self.gate(c.PATHEDGE_REPORT_POST_014),
            pathedge_generation_live=True))

    def test_reverse_generation_fails(self):
        c = self.compat
        self.assertFalse(c.lanes_match(
            "pathedge", self.gate(c.PATHEDGE_REPORT_POST_014),
            self.gate(c.PATHEDGE_REPORT_PRE_014),
            pathedge_generation_live=True))

    def test_known_to_unknown_fails(self):
        c = self.compat
        self.assertFalse(c.lanes_match(
            "pathedge", self.gate(c.PATHEDGE_REPORT_PRE_014),
            self.gate("0" * 64), pathedge_generation_live=True))
        self.assertFalse(c.lanes_match(
            "pathedge", self.gate("0" * 64),
            self.gate(c.PATHEDGE_REPORT_POST_014),
            pathedge_generation_live=True))

    def test_exception_expires_off_the_0131_baseline(self):
        c = self.compat
        self.assertFalse(c.lanes_match(
            "pathedge", self.gate(c.PATHEDGE_REPORT_PRE_014),
            self.gate(c.PATHEDGE_REPORT_POST_014),
            pathedge_generation_live=False))

    def test_identical_gates_always_pass(self):
        c = self.compat
        self.assertTrue(c.lanes_match("pathedge", self.gate("f" * 64),
                                      self.gate("f" * 64)))
        # after a repin both lanes share the 0.14.x digest: byte identity.
        same = self.gate(c.PATHEDGE_REPORT_POST_014)
        self.assertTrue(c.lanes_match("pathedge", same, dict(same),
                                      pathedge_generation_live=False))

    def test_any_other_difference_fails_even_in_the_window(self):
        c = self.compat
        base = self.gate(c.PATHEDGE_REPORT_PRE_014)
        moved = self.gate(c.PATHEDGE_REPORT_POST_014)
        moved["tasks"][0]["exitcode"] = "1"
        self.assertFalse(c.lanes_match("pathedge", base, moved,
                                       pathedge_generation_live=True))

    def test_other_cases_never_take_the_exception(self):
        c = self.compat
        self.assertFalse(c.lanes_match(
            "links", self.gate(c.PATHEDGE_REPORT_PRE_014),
            self.gate(c.PATHEDGE_REPORT_POST_014),
            pathedge_generation_live=True))

    def test_staged_name_constant_matches_the_fixture_construction(self):
        c = self.compat
        # the invariant checks the same name the run loop stages
        self.assertIn("$(touch PWNED)", c.PATHEDGE_PARENT_NAME)
        text = ("derivedFrom[0] FHGFF3 translatedFrom: not checked ("
                "parents/" + c.PATHEDGE_PARENT_NAME + ": No ;~ header)")
        self.assertIn("parents/" + c.PATHEDGE_PARENT_NAME, text)
        self.assertIn(": not checked (", text)


if __name__ == "__main__":
    unittest.main()
