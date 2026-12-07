"""Maze difficulty follows its three route segments, not its two color rounds."""
import json
import math
import unittest
from game_server import Game
from live_game import GEOMETRY, REFS, packet


class DifficultyTests(unittest.TestCase):
    def game(self, checkpoint, x=500, y=500):
        game = Game(GEOMETRY, {p:json.loads(json.dumps(REFS)) for p in 'AB'})
        game.views = {'A':1,'B':1}
        game.ingest('A',packet(x=x),1)
        game.ingest('B',packet(y=y),1)
        game.started,game.wait_neutral,game.phase = True,False,'NAVIGATE'
        game.cleared = [0,1,2]
        game.checkpoint,game.gate = checkpoint,min(checkpoint,1)
        game.position = dict(GEOMETRY['start'] if not checkpoint else GEOMETRY['checkpoints'][checkpoint-1])
        game.position.pop('id',None)
        return game

    def test_same_small_push_moves_progressively_farther(self):
        distances=[]
        for checkpoint in range(3):
            game=self.game(checkpoint,x=700)
            before=dict(game.position)
            game.tick(.02,1)
            distances.append(game.position['x']-before['x'])
            self.assertEqual(game.position['y'],before['y'])
        self.assertGreater(distances[0],0)
        self.assertAlmostEqual(distances[1]/distances[0],1.5)
        self.assertAlmostEqual(distances[2]/distances[0],2.0)

    def test_diagonal_remains_normalized_and_neutral_never_drifts(self):
        for checkpoint,multiplier in enumerate((1.6,2.4,3.2)):
            game=self.game(checkpoint,x=900,y=100)
            before=dict(game.position)
            game.tick(.02,1)
            distance=math.hypot(game.position['x']-before['x'],game.position['y']-before['y'])
            self.assertAlmostEqual(distance,110*.02*multiplier)
            game=self.game(checkpoint)
            before=dict(game.position)
            game.tick(.02,1)
            self.assertEqual(game.position,before)

    def test_same_input_near_wall_is_less_forgiving_on_final_segment(self):
        easy=self.game(0,y=100)
        hard=self.game(2,y=100)
        # Backtracking is possible on revealed roads; use the same boundary position
        # and input to isolate movement response from the road's decorative geometry.
        for game in (easy,hard):
            game.position={'x':65,'y':368}
            game.tick(.05,1)
        self.assertEqual(easy.phase,'NAVIGATE')
        self.assertEqual(hard.phase,'REVEAL')
        self.assertTrue(hard.wait_neutral)
        self.assertIn('Off the path',hard.notice)
        self.assertEqual(hard.position,{'x':550,'y':165})
        self.assertEqual(hard.movement_multiplier(),3.2)
        # Held input cannot immediately move again after a failure.
        hard.tick(.05,1)
        self.assertEqual(hard.position,{'x':550,'y':165})

    def test_checkpoints_change_profile_and_restart_restores_easy(self):
        game=self.game(0)
        game.position={'x':275,'y':155}
        game.tick(.02,1)
        self.assertEqual(game.checkpoint,1)
        self.assertEqual(game.movement_multiplier(),2.4)
        game.phase,game.wait_neutral='NAVIGATE',False
        game.position={'x':550,'y':165}
        game.tick(.02,1)
        nav=game.snapshot('A',1,1)['publicState']['navigation']
        self.assertEqual(nav['segmentIndex'],2)
        self.assertEqual(nav['colorRoundCount'],2)
        self.assertEqual(nav['movementMultiplier'],3.2)
        self.assertEqual(nav['difficulty'],'Hard')
        self.assertEqual(game.gate,1)
        game.reset()
        self.assertEqual(game.movement_multiplier(),1.6)

    def test_horizontal_and_vertical_receive_equal_boosts(self):
        for checkpoint in range(3):
            horizontal=self.game(checkpoint,x=900)
            vertical=self.game(checkpoint,y=100)
            hx,vy=horizontal.position['x'],vertical.position['y']
            horizontal.tick(.02,1);vertical.tick(.02,1)
            self.assertAlmostEqual(horizontal.position['x']-hx,vertical.position['y']-vy)

    def test_new_attempt_requires_fresh_sensors_and_keeps_joystick_setup(self):
        game=self.game(2)
        joystick={p:{k:game.calibration[p][k] for k in ('neutral','right','down')} for p in 'AB'}
        self.assertTrue(all(game.ready(p) for p in 'AB'))
        game.prepare_navigation()
        self.assertFalse(game.started)
        self.assertEqual(game.checkpoint,0)
        for p in 'AB':
            self.assertFalse(game.ready(p))
            self.assertEqual(game.calibration[p],joystick[p])
            self.assertFalse(game.history[p])
        with self.assertRaises(ValueError):game.start(1)
        # A completed camera/voice session never supplies the missing maze references.
        game.calibration['A'].update({k:REFS[k] for k in ('empty','red','yellow','blue')})
        self.assertTrue(game.ready('A'))
        self.assertFalse(game.ready('B'))
        with self.assertRaises(ValueError):game.start(1)
        game.calibration['B'].update(bright=100,dark=0)
        game.start(1)
        self.assertTrue(game.started)
        game.prepare_navigation()
        self.assertFalse(any(game.ready(p) for p in 'AB'))
