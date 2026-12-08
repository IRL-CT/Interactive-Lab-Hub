from pathlib import Path
import json
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from game_server import Game
from live_game import GEOMETRY,REFS,packet

class DirectionTests(unittest.TestCase):
    def test_a_inversion_preserves_b_axes_calibration_and_game_progress(self):
        game=Game(GEOMETRY,{p:json.loads(json.dumps(REFS)) for p in 'AB'})
        game.ingest('A',packet(x=900,y=100),1)
        game.ingest('B',packet(x=900,y=100),1)
        before=json.loads(json.dumps(game.calibration))
        game.position={'x':200,'y':200};game.cleared=[0];game.checkpoint=1
        game.set_horizontal_inverted('A',True)
        self.assertEqual(game.axes('A'),(-1,1))
        self.assertEqual(game.axes('B'),(-1,1))
        self.assertEqual(game.position,{'x':200,'y':200})
        self.assertEqual(game.cleared,[0]);self.assertEqual(game.checkpoint,1)
        self.assertEqual(game.calibration,before);self.assertTrue(game.wait_neutral)
        self.assertTrue(game.snapshot('A',1,1)['publicState']['hardware']['A']['invertHorizontal'])
        game.set_horizontal_inverted('A',True)
        self.assertEqual(game.axes('A'),(-1,1))
        game.set_horizontal_inverted('A',False)
        self.assertEqual(game.axes('A'),(1,1))

    def test_b_and_invalid_values_cannot_change_a_direction(self):
        game=Game(GEOMETRY)
        game.set_horizontal_inverted('B',True)
        self.assertTrue(game.invert_horizontal_b)
        with self.assertRaises(ValueError):game.set_horizontal_inverted('C',True)
        with self.assertRaises(ValueError):game.set_horizontal_inverted('A','true')
        self.assertFalse(game.invert_horizontal)

    def test_b_inversion_only_changes_horizontal_and_survives_reset(self):
        game=Game(GEOMETRY,{p:json.loads(json.dumps(REFS)) for p in 'AB'})
        for p in 'AB': game.ingest(p,packet(x=900,y=100),1)
        self.assertEqual(game.axes('A'),(1,1))
        self.assertEqual(game.axes('B'),(-1,1))
        game.set_horizontal_inverted('B',False)
        self.assertEqual(game.axes('B'),(1,1))
        self.assertEqual(game.axes('A'),(1,1))
        game.set_horizontal_inverted('B',True)
        game.reset()
        self.assertEqual(game.axes('B'),(-1,1))
        self.assertTrue(game.snapshot('B',1,1)['publicState']['hardware']['B']['invertHorizontal'])
