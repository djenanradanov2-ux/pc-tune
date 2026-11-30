"""Uses fake settings only; never changes the real system. Run: python3 test_pc_tune.py"""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pc_tune as app


class UndoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.value = Path(folder.name) / "value"
        self.value.write_text("balanced")
        # Writes to a temporary file instead of changing a real setting.
        self.fake = app.Tweak("power", "Fake", "", "performance", ("balanced", "power-saver"),
                              self.value.read_text,
                              lambda v: ["sh", "-c", 'printf %s "$1" > "$2"', "sh", v, str(self.value)])
        for name, new in (("STATE", Path(folder.name) / "state/undo.json"), ("TWEAKS", [self.fake])):
            patcher = patch.object(app, name, new)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_optimize_then_undo(self):
        app.optimize({"power"})
        self.assertEqual(self.value.read_text(), "performance")
        app.optimize({"power"})  # must not replace the original value
        self.assertEqual(app.load_undo(), {"power": "balanced"})
        app.undo()
        self.assertEqual(self.value.read_text(), "balanced")
        self.assertEqual(app.load_undo(), {})

    def test_unselected_and_unknown_values_are_left_alone(self):
        app.optimize(set())
        self.assertEqual(self.value.read_text(), "balanced")
        self.value.write_text("custom")
        app.optimize({"power"})
        self.assertEqual(self.value.read_text(), "custom")
        self.assertEqual(app.load_undo(), {})

    def test_undo_keeps_later_user_change(self):
        app.optimize({"power"})
        self.value.write_text("power-saver")
        app.undo()
        self.assertEqual(self.value.read_text(), "power-saver")
        self.assertEqual(app.load_undo(), {})

    def test_cancelled_change_leaves_nothing_to_undo(self):
        self.fake.command = lambda value: ["false"]
        self.assertIn("Cancelled", app.optimize({"power"})[0])
        self.assertEqual(app.load_undo(), {})

    def test_failed_undo_can_be_retried(self):
        app.optimize({"power"})
        self.fake.command = lambda value: ["false"]
        app.undo()
        self.assertEqual(app.load_undo(), {"power": "balanced"})

    def test_unreadable_setting_keeps_undo(self):
        app.optimize({"power"})
        self.fake.read = lambda: app.UNAVAILABLE
        app.undo()
        self.assertEqual(app.load_undo(), {"power": "balanced"})

    def test_damaged_undo_file_is_not_overwritten(self):
        app.STATE.parent.mkdir()
        app.STATE.write_text("damaged")
        with self.assertRaises(ValueError):
            app.optimize({"power"})
        self.assertEqual(app.STATE.read_text(), "damaged")
        self.assertEqual(self.value.read_text(), "balanced")


class SchedulerTest(unittest.TestCase):
    def test_reads_kernel_state(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, "SCHED", Path(folder)):
            self.assertEqual(app.read_scheduler(), app.UNAVAILABLE)
            (Path(folder) / "state").write_text("disabled\n")
            self.assertEqual(app.read_scheduler(), "off")
            (Path(folder) / "state").write_text("enabled\n")
            (Path(folder) / "root").mkdir()
            for name, expected in (("bpfland_1.1.4", "bpfland"), ("lavd", "lavd")):
                (Path(folder) / "root/ops").write_text(name + "\n")
                self.assertEqual(app.read_scheduler(), expected)


class HardwareTest(unittest.TestCase):
    def test_wifi(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(app, "NET", Path(folder)):
            self.assertEqual(app.read_wifi(), app.UNAVAILABLE)  # no Wi-Fi adapter
            (Path(folder) / "wlan0/wireless").mkdir(parents=True)
            for text, expected in (("Power save: on", "power saving on"),
                                   ("Power save: off", "power saving off"),
                                   ("unexpected", app.UNAVAILABLE)):
                with patch.object(app, "output", return_value=text):
                    self.assertEqual(app.read_wifi(), expected)
            for value, setting in (("power saving on", "on"), ("power saving off", "off")):
                self.assertEqual(app.wifi_command(value),
                                 ["pkexec", "iw", "dev", "wlan0", "set", "power_save", setting])

    def test_boost(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(app, "BOOST", Path(folder) / "boost"):
            self.assertEqual(app.read_boost(), app.UNAVAILABLE)  # not supported
            for value in ("on", "off"):
                # Runs the real write against a temporary file, without pkexec.
                subprocess.run(app.boost_command(value)[1:], check=True)
                self.assertEqual(app.read_boost(), value)


if __name__ == "__main__":
    unittest.main()
