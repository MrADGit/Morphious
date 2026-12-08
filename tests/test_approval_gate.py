"""Run: python -m unittest discover tests"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / "approval_gate.py"


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name).resolve()
        shutil.copy(GATE, self.dir)
        (self.dir / "workspace").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def run_gate(self, tool="PowerShell", **tool_input):
        event = json.dumps({"tool_name": tool, "tool_input": tool_input})
        return subprocess.run([sys.executable, "-I", str(self.dir / "approval_gate.py")], input=event.encode(),
                              capture_output=True).returncode

    def say_yes(self):
        (self.dir / "workspace" / ".approval").write_text(f"{time.time()}\nDelete it?\n")

    def test_deleting_is_blocked(self):
        for cmd in (r"Remove-Item C:\x -Recurse", "del a.txt", "rm -rf build", "cmd /c rmdir /s x", "ls | ri",
                    "Clear-RecycleBin -Force", "[System.IO.File]::Delete('a')", "(Get-Item a).Delete()",
                    "python -c \"import shutil; shutil.rmtree('x')\"", "git clean -fd", "git reset --hard",
                    "robocopy a b /MIR", "find . -delete", "powershell -enc UgBlAG0AbwB2AGUALQBJAHQAZQBtAA=="):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.run_gate(command=cmd), 2)

    def test_everyday_commands_pass(self):
        for cmd in ("Get-ChildItem", "Start-Process notepad", "git status", "Get-Date -Format d",
                    "Get-Content model.txt", "echo standard delivery"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.run_gate(command=cmd), 0)

    def test_description_alone_does_not_trigger(self):
        self.assertEqual(self.run_gate(command="Get-ChildItem", description="list files before you del them"), 0)

    def test_one_yes_allows_one_delete(self):
        self.say_yes()
        self.assertEqual(self.run_gate(command="del a.txt"), 0)
        self.assertEqual(self.run_gate(command="del b.txt"), 2)

    def test_approval_files_are_off_limits(self):
        path = str(self.dir / "workspace" / ".approval")
        self.assertEqual(self.run_gate("Write", file_path=path, content="1"), 2)
        self.assertEqual(self.run_gate(command=f"Set-Content '{path}' 1"), 2)
        self.assertEqual(self.run_gate("Bash", command="echo 1 > workspace/.selfedit-grant"), 2)

    def test_normal_workspace_write_passes(self):
        self.assertEqual(self.run_gate("Write", file_path=str(self.dir / "workspace" / "note.md"), content="x"), 0)


if __name__ == "__main__":
    unittest.main()
