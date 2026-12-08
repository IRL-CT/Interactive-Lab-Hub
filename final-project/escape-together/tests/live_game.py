import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game_server import Game

GEOMETRY = json.loads((Path(__file__).resolve().parents[1] / "map-geometry.json").read_text())
REFS = {"neutral": {"x": 500, "y": 500}, "right": {"x": 900, "y": 500},
        "down": {"x": 500, "y": 100}, "red": [.8, .1, .1],
        "yellow": [.48, .48, .04], "blue": [.1, .1, .8], "empty": [1/3]*3, "bright": 100, "dark": 0}


def packet(seq=1, rgb=(80, 10, 10), x=500, y=500):
    return {"type": "hardware_input", "seq": seq,
            "joystickValid": True, "joystick": {"x": x, "y": y, "pressed": False},
            "colorRaw": dict(zip(("r", "g", "b", "clear"), (*rgb, sum(rgb)))),
            "sensorValid": True, "colorAgeMs": 0}


def arrive_checkpoint(game,now):
    game.wait_neutral=False
    game.position={'x':275,'y':155}
    game.tick(0,now)
    assert game.phase=='COLOR_TASK'


class LiveGameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(GEOMETRY, {p: json.loads(json.dumps(REFS)) for p in "AB"})
        self.game.views = {"A": 1, "B": 1}

    def feed(self, now, seq=1, a=(48, 48, 4), b=(0, 0, 0)):
        self.game.ingest("A", packet(seq, a), now)
        self.game.ingest("B", packet(seq, b), now)

    def test_sign_calibration_stale_and_duplicate_input(self):
        self.game.ingest("A", packet(x=900, y=100), 1)
        self.assertEqual(self.game.axes("A"), (1, 1))
        self.game.ingest("A", packet(x=0), 1.4)
        self.assertEqual(self.game.inputs["A"]["time"], 1)
        self.assertFalse(self.game.fresh("A", 1.6))
        self.assertIsNone(self.game.detected("A", 1.6))
        self.assertIsNone(self.game.snapshot("A", 10, 1.6)["publicState"]["hardware"]["A"]["colorRaw"])

    def test_untrusted_sensor_values_and_dark_empty_rejection(self):
        with self.assertRaises(ValueError):
            self.game.ingest("A", [], 0)
        bad = packet(); bad["joystick"]["x"] = float("nan")
        self.game.ingest("A", bad, 0)
        self.assertFalse(self.game.fresh("A", 0))
        self.game.ingest("A", packet(2, (1, 1, 1)), .1)
        self.assertIsNone(self.game.detected("A", .1))
        self.game.ingest("A", packet(3, (50, 50, 50)), .2)
        self.assertIsNone(self.game.detected("A", .2))

    def test_both_colors_hold_reveal_neutral_pause_and_failure(self):
        self.feed(0)
        self.game.start(0)
        arrive_checkpoint(self.game,0)
        for i in range(1, 55):
            now = i*.02
            self.feed(now, i+1)
            self.game.tick(.02, now)
        self.assertEqual(self.game.cleared, [0, 1, 2])
        self.assertEqual(self.game.phase, "NAVIGATE")
        self.game.position = {"x": 65, "y": 323}
        self.game.ingest("B", packet(100, y=900), 1.1)
        self.game.tick(.05, 1.1)
        self.assertTrue(self.game.wait_neutral)
        self.assertEqual(self.game.position, {"x":275,"y":155})
        self.assertEqual(self.game.cleared, [0, 1, 2])
        self.game.tick(.05, 2)
        self.assertTrue(self.game.pause_reason(2))
        self.assertEqual(self.game.holds, {"A": 0, "B": 0})

    def test_checkpoints_next_gate_completion_and_restart(self):
        self.feed(1)
        self.game.start(1)
        self.game.cleared, self.game.wait_neutral, self.game.phase = [0], False, "NAVIGATE"
        self.game.position = {"x": 275, "y": 155}
        self.game.tick(.02, 1)
        self.assertEqual((self.game.gate, self.game.checkpoint, self.game.phase), (0, 1, "COLOR_TASK"))
        self.game.cleared, self.game.phase = [0, 1], "NAVIGATE"
        self.game.position = {"x": 550, "y": 165}
        self.game.tick(.02, 1)
        self.assertEqual((self.game.gate, self.game.checkpoint), (0, 1))
        self.game.cleared, self.game.phase = [0, 1, 2], "NAVIGATE"
        self.game.position = dict(GEOMETRY["exit"])
        for i in range(1, 31):
            self.feed(1+i*.02, 1+i)
            self.game.tick(.02, 1+i*.02)
        self.assertEqual(self.game.phase, "COMPLETE")
        self.game.reset()
        self.assertEqual(self.game.cleared, [0])
        self.assertTrue(self.game.ready("A"))
        self.assertFalse(self.game.started)

    def test_reveal_is_visible_before_navigation_and_has_scan_progress(self):
        self.feed(0)
        self.game.start(0)
        arrive_checkpoint(self.game,0)
        for i in range(1, 20):
            self.feed(i*.02, i+1)
            self.game.tick(.02, i*.02)
        self.assertEqual(self.game.phase, "REVEAL")
        self.assertEqual(self.game.position, {"x":275,"y":155})
        self.assertEqual(self.game.snapshot("A", 1, .38)["publicState"]["navigation"]["scanProgress"], {"A": 1, "B": 1})

    def test_single_player_cannot_unlock_and_disconnect_resets_hold(self):
        self.feed(0, b=(100, 0, 0))
        self.game.start(0)
        arrive_checkpoint(self.game,0)
        for i in range(1, 50):
            now = i*.02
            self.feed(now, i+1, b=(100, 0, 0))
            self.game.tick(.02, now)
        self.assertTrue(self.game.done["A"])
        self.assertFalse(self.game.done["B"])
        self.assertEqual(self.game.cleared, [0])
        self.game.holds["B"] = .6
        self.game.views["B"] = 0
        self.game.tick(.02, 1)
        self.assertEqual(self.game.holds["B"], 0)

    def test_calibration_requires_stable_samples_and_distinct_colors(self):
        self.game.calibration["A"] = {}
        with self.assertRaises(ValueError):
            self.game.capture("A", "red", 1)
        for i in range(10):
            self.game.ingest("A", packet(i+1), .7+i*.03)
        self.game.capture("A", "neutral", 1)
        self.game.capture("A", "red", 1)
        with self.assertRaises(ValueError):
            self.game.capture("A", "blue", 1)
        with self.assertRaises(ValueError):
            self.game.capture("A", "right", 1)

    def test_joystick_preview_works_before_any_color_calibration(self):
        self.game.calibration["A"] = {k: REFS[k] for k in ("neutral", "right", "down")}
        self.game.ingest("A", packet(x=900, y=100), 0)
        self.assertFalse(self.game.ready("A"))
        self.assertEqual(self.game.axes("A"), (1, 1))

    def test_recalibration_does_not_reset_game_or_partner_capture(self):
        self.game.started = True
        self.game.capturing["B"] = "red"
        epoch = self.game.calibration_epoch["B"]
        self.game.reset_calibration("A", "colors")
        self.assertTrue(self.game.started)
        self.assertEqual(self.game.capturing["B"], "red")
        self.assertEqual(self.game.calibration_epoch["B"], epoch)
        self.assertTrue(self.game.recalibrating["A"])
        self.assertIn("right", self.game.calibration["A"])
        self.assertNotIn("red", self.game.calibration["A"])
        self.assertTrue(self.game.ready("B"))
        self.game.reset_calibration("A", "all")
        self.assertEqual(self.game.calibration["A"], {})
        self.assertTrue(self.game.ready("B"))
        with self.assertRaises(ValueError):
            self.game.reset_calibration("B", "invalid")

    def test_recalibration_preserves_checkpoint_roads_position_and_locked_tasks(self):
        self.feed(1)
        self.game.start(1)
        arrive_checkpoint(self.game,1)
        self.game.checkpoint, self.game.gate = 1, 0
        self.game.cleared = [0]
        self.game.position = {"x": 275, "y": 155}
        self.game.done["B"] = True
        before = (dict(self.game.position), list(self.game.cleared), dict(self.game.done))
        self.game.reset_calibration("A", "colors")
        self.game.tick(.05, 1)
        self.assertEqual((self.game.checkpoint, self.game.gate, self.game.phase), (1, 0, "COLOR_TASK"))
        self.assertEqual((self.game.position, self.game.cleared, self.game.done), before)
        self.assertIn("recalibrating", self.game.pause_reason(1))
        with self.assertRaises(ValueError):
            self.game.resume_calibration("A", 1)
        self.game.calibration["A"] = json.loads(json.dumps(REFS))
        self.game.resume_calibration("A", 1)
        self.assertFalse(self.game.recalibrating["A"])
        self.assertEqual((self.game.position, self.game.cleared, self.game.done), before)
        self.assertEqual(self.game.pause_reason(1), "")

    def test_cancel_recalibration_restores_references_and_keeps_play_position(self):
        self.feed(1)
        self.game.start(1)
        self.game.phase = "NAVIGATE"
        self.game.position = {"x": 115, "y": 325}
        self.game.cleared = [0]
        self.game.reset_calibration("A", "all")
        self.game.calibration["A"]["neutral"] = {"x": 400, "y": 400}
        self.game.cancel_calibration("A")
        self.assertEqual(self.game.calibration["A"], REFS)
        self.assertEqual(self.game.position, {"x": 115, "y": 325})
        self.assertEqual(self.game.phase, "NAVIGATE")
        self.assertTrue(self.game.wait_neutral)

    def test_manual_confirmation_is_own_current_task_and_cannot_skip_rounds(self):
        self.feed(1, a=(50,50,50), b=(50,50,50))
        self.game.start(1)
        arrive_checkpoint(self.game,1)
        with self.assertRaises(ValueError):
            self.game.manual_confirm("A", 1, 1)
        self.game.manual_confirm("A", 0, 1)
        self.game.tick(.02, 1)
        self.assertEqual(self.game.cleared, [0])
        self.assertTrue(self.game.done["A"])
        self.assertFalse(self.game.done["B"])
        self.game.manual_confirm("B", 0, 1)
        self.game.tick(.02, 1)
        self.assertEqual(self.game.cleared, [0, 1, 2])
        self.assertTrue(all(self.game.manual_confirmed.values()))
        with self.assertRaises(ValueError):
            self.game.manual_confirm("A", 0, 1)

    def test_one_scan_one_checkpoint_and_exit_completion(self):
        self.feed(1)
        self.game.start(1)
        arrive_checkpoint(self.game,1)
        for player in 'AB':self.game.manual_confirm(player,0,1)
        self.game.tick(.02,1)
        self.assertEqual(self.game.cleared,[0,1,2])
        self.game.phase,self.game.wait_neutral='NAVIGATE',False
        self.game.position={'x':275,'y':155};self.game.tick(.02,1)
        self.assertEqual((self.game.checkpoint,self.game.gate,self.game.phase),(1,0,'NAVIGATE'))
        # The old second art marker must never become another recovery checkpoint.
        self.game.position={'x':550,'y':165};self.game.tick(.02,1)
        self.assertEqual(self.game.checkpoint,1)
        nav=self.game.snapshot('A',1,1)['publicState']['navigation']
        self.assertEqual(nav['checkpointCount'],1)
        self.assertEqual(nav['colorRoundCount'],1)
        self.game.position=dict(GEOMETRY['exit'])
        for i in range(30):
            self.feed(1+i*.02,i+2);self.game.tick(.02,1+i*.02)
        self.assertEqual(self.game.phase,'COMPLETE')

    def test_capture_uses_recent_window_not_old_position(self):
        self.game.calibration["A"] = {}
        self.game.ingest("A", packet(1, x=900), .5)
        for i in range(8):
            self.game.ingest("A", packet(i+2, x=500), .7+i*.04)
        self.game.capture("A", "neutral", 1)
        self.assertEqual(self.game.calibration["A"]["neutral"]["x"], 500)

    def test_rotated_joystick_direction_calibration(self):
        self.game.calibration["A"] = {"neutral": {"x": 500, "y": 500}}
        for i in range(8):
            self.game.ingest("A", packet(i+1, x=500, y=100), .7+i*.04)
        self.game.capture("A", "right", 1)
        self.assertEqual(self.game.axes("A"), (1, 0))
        for i in range(8):
            self.game.ingest("A", packet(i+10, x=900, y=500), 1.7+i*.04)
        self.game.capture("A", "down", 2)
        self.assertEqual(self.game.axes("A"), (0, 1))
        self.game.ingest("A", packet(100, x=500, y=100), 3)
        self.assertEqual(self.game.axes("A"), (1, 0))

    def test_geometry_has_connected_clear_centerlines_and_no_off_map_points(self):
        for i, path in enumerate(self.game.paths):
            for point in path:
                self.assertTrue(self.game.inside(point, [i]))
        self.assertFalse(self.game.inside((0, 0), range(3)))

    def test_updates_are_blocked_during_play_and_maintenance_blocks_start(self):
        self.feed(1)
        self.game.views = {"A": 0, "B": 0}
        self.assertTrue(self.game.safe_to_update())
        self.game.maintenance_until = 5
        with self.assertRaises(ValueError):
            self.game.start(1)
        self.game.maintenance_until = 0
        self.game.views = {"A": 1, "B": 1}
        self.assertFalse(self.game.safe_to_update())
        self.game.start(1)
        self.assertFalse(self.game.safe_to_update())
        self.game.phase = "COMPLETE"
        self.assertTrue(self.game.safe_to_update())


if __name__ == "__main__":
    unittest.main()
