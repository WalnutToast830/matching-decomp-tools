"""config.run_compiler: armcc.exe directly on Windows, through Wine elsewhere. needs neither.
    python -I tools/test_compiler_runner.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config


@unittest.skipIf(os.name == "nt", "Wine is for other systems")
class WineTests(unittest.TestCase):
    def test_paths_there_and_back(self):
        self.assertEqual(config.compiler_path(Path("/home/a b/x.cpp")), "Z:\\home\\a b\\x.cpp")
        log = '"Z:\\home\\a b\\x.cpp", line 7: Error: #256 (declared at line 11 of "Z:\\home\\i\\a/B.h")\n"rel.h", line 1: w\n'
        self.assertEqual(config.compiler_log(log),
                         '"/home/a b/x.cpp", line 7: Error: #256 (declared at line 11 of "/home/i/a/B.h")\n"rel.h", line 1: w\n')

    def test_the_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "cc/4.1/b1/include").mkdir(parents=True)
            keep = {k: v for k, v in os.environ.items() if not k.startswith(("WINE", "ARMCC", "MATCH_WINE"))}
            done = mock.Mock(returncode=1, stdout='"Z:\\p\\x.cpp", line 1: Error: e\n', stderr="")
            with mock.patch.dict(os.environ, keep, clear=True), mock.patch.object(config, "ARMCC_SET", root / "cc"), \
                    mock.patch.object(config, "ROOT", root), mock.patch.object(config.shutil, "which", lambda n: "/bin/" + n), \
                    mock.patch.object(config.subprocess, "run", return_value=done) as run:
                code, log = config.run_compiler("4.1/b1", ["-c", "-I", Path("/p/include"), Path("/p/x.cpp")])
            self.assertEqual((code, log), (1, '"/p/x.cpp", line 1: Error: e\n'))
            self.assertEqual(run.call_args.args[0], ["/bin/wine", str(root / "cc/4.1/b1/bin/armcc.exe"), "-c", "-I",
                                                     "Z:\\p\\include", "Z:\\p\\x.cpp"])
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["ARMCC41INC"], config.compiler_path(root / "cc/4.1/b1/include"))
            self.assertEqual(env["WINEPREFIX"], str(root / "build" / "wine"))

    def test_no_wine_says_so(self):
        with mock.patch.object(config.shutil, "which", return_value=None):
            self.assertIsNone(config.compiler_runner())
            with self.assertRaises(SystemExit):
                config.run_compiler("4.1/b1", [])


class PathTests(unittest.TestCase):
    def test_a_path_outside_the_project_is_its_name(self):
        self.assertEqual(config.in_project("C:\\Users\\someone\\a.cpp"), "a.cpp")
        self.assertEqual(config.in_project("/home/someone/a.cpp"), "a.cpp")
        self.assertEqual(config.in_project(config.ROOT / "build" / "a.cpp"), "build/a.cpp")


if __name__ == "__main__":
    unittest.main()
