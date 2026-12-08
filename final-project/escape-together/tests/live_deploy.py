import importlib.util
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


updater = module("auto_update", ROOT / "deploy/auto_update.py")
legacy = module("stop_legacy", ROOT / "deploy/stop_legacy.py")


class DeploymentTests(unittest.TestCase):
    def test_only_known_legacy_programs_are_selected(self):
        home = Path("/home/pi")
        self.assertTrue(legacy.is_legacy(["python", "sensor_server.py"], home/"idd-hardware", home))
        self.assertTrue(legacy.is_legacy(["python3", "game_server.py"], home/"escape-live", home))
        self.assertFalse(legacy.is_legacy(["python3", "game_server.py"], home/"other-project", home))
        self.assertFalse(legacy.is_legacy(["node", "sensor_server.py"], home/"idd-hardware", home))

    def test_git_update_defers_while_playing_then_fast_forwards_when_idle(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            remote = base / "remote"
            remote.mkdir()
            def git(*args):
                return subprocess.check_output(["git", "-C", str(remote), *args], stderr=subprocess.DEVNULL, text=True).strip()
            git("init", "-b", "Fall2026")
            source = remote / updater.SUBDIR
            source.mkdir(parents=True)
            for filename in ("game_server.py", "sensor_server.py"):
                (source / filename).write_text("print('old')\n")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "initial")
            subprocess.check_call(["git", "clone", "--depth=1", "--branch", "Fall2026", remote.as_uri(), str(base/"repository")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            initial = git("rev-parse", "HEAD")
            (source / "game_server.py").write_text("print('new')\n")
            git("add", ".")
            git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "update")
            newest = git("rev-parse", "HEAD")
            args = SimpleNamespace(base=str(base), role="A", host_a="127.0.0.1")
            real_command = updater.command
            services = []
            def commands(*values, **kwargs):
                if values[0] == "systemctl":
                    services.append(values)
                    return ""
                return real_command(*values, **kwargs)
            with patch.object(updater, "request", return_value={"safeToUpdate": False}), patch.object(updater, "command", side_effect=commands):
                updater.main(args)
            self.assertEqual(real_command("git", "-C", str(base/"repository"), "rev-parse", "HEAD"), initial)
            self.assertEqual(services, [])
            with patch.object(updater, "request", return_value={"safeToUpdate": True, "ok": True}), patch.object(updater, "command", side_effect=commands):
                updater.main(args)
            self.assertEqual(real_command("git", "-C", str(base/"repository"), "rev-parse", "HEAD"), newest)
            self.assertEqual(services, [("systemctl", "--user", "restart", "escape-game.service")])


if __name__ == "__main__":
    unittest.main()
