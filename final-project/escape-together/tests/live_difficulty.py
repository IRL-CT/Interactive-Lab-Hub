"""Maze difficulty follows its two navigation legs and its one shared scan."""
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
        game.checkpoint,game.gate = checkpoint,0
        game.position = dict(GEOMETRY['start'] if not checkpoint else GEOMETRY['checkpoints'][checkpoint-1])
        game.position.pop('id',None)
        return game

    def test_same_small_push_moves_progressively_farther(self):
        distances=[]
        for checkpoint in range(2):
            game=self.game(checkpoint,x=700)
            before=dict(game.position)
            game.tick(.02,1)
            distances.append(game.position['x']-before['x'])
            self.assertEqual(game.position['y'],before['y'])
        self.assertGreater(distances[0],0)
        self.assertAlmostEqual(distances[1]/distances[0],2.0)

    def test_diagonal_remains_normalized_and_neutral_never_drifts(self):
        for checkpoint,multiplier in enumerate((1.6,3.2)):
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
        hard=self.game(1,y=100)
        # Backtracking is possible on revealed roads; use the same boundary position
        # and input to isolate movement response from the road's decorative geometry.
        for game in (easy,hard):
            game.position={'x':65,'y':368}
            game.tick(.05,1)
        self.assertEqual(easy.phase,'NAVIGATE')
        self.assertEqual(hard.phase,'REVEAL')
        self.assertTrue(hard.wait_neutral)
        self.assertIn('Off the path',hard.notice)
        self.assertEqual(hard.position,{'x':275,'y':155})
        self.assertEqual(hard.movement_multiplier(),3.2)
        # Held input cannot immediately move again after a failure.
        hard.tick(.05,1)
        self.assertEqual(hard.position,{'x':275,'y':155})

    def test_checkpoints_change_profile_and_restart_restores_easy(self):
        game=self.game(0)
        game.position={'x':275,'y':155}
        game.tick(.02,1)
        self.assertEqual(game.checkpoint,1)
        self.assertEqual(game.movement_multiplier(),3.2)
        game.phase,game.wait_neutral='NAVIGATE',False
        game.position={'x':275,'y':155}
        game.tick(.02,1)
        nav=game.snapshot('A',1,1)['publicState']['navigation']
        self.assertEqual(nav['segmentIndex'],1)
        self.assertEqual(nav['colorRoundCount'],1)
        self.assertEqual(nav['movementMultiplier'],3.2)
        self.assertEqual(nav['difficulty'],'Hard')
        self.assertEqual(game.gate,0)
        game.reset()
        self.assertEqual(game.movement_multiplier(),1.6)

    def test_horizontal_and_vertical_receive_equal_boosts(self):
        for checkpoint in range(2):
            horizontal=self.game(checkpoint,x=900)
            vertical=self.game(checkpoint,y=100)
            hx,vy=horizontal.position['x'],vertical.position['y']
            horizontal.tick(.02,1);vertical.tick(.02,1)
            self.assertAlmostEqual(horizontal.position['x']-hx,vertical.position['y']-vy)

    def test_new_attempt_reuses_references_and_explicit_recalibration_keeps_progress(self):
        game=self.game(1)
        saved=json.loads(json.dumps(game.calibration))
        game.prepare_navigation()
        self.assertFalse(game.started)
        self.assertEqual(game.checkpoint,0)
        self.assertEqual(game.calibration,saved)
        self.assertTrue(all(game.ready(p) for p in 'AB'))
        game.start(1)
        game.cleared=[0,1,2];game.checkpoint=1;game.position={'x':275,'y':155}
        game.reset_calibration('B','colors')
        self.assertFalse(game.ready('B'))
        self.assertTrue(game.ready('A'))
        self.assertEqual(game.checkpoint,1)
        self.assertEqual(game.cleared,[0,1,2])
        game.cancel_calibration('B')
        self.assertEqual(game.calibration,saved)

    def test_missing_setup_is_filled_automatically_but_explicit_recalibration_is_never_overwritten(self):
        game=Game(GEOMETRY)
        game.views={'A':1,'B':1}
        self.assertFalse(game.automatic_setup(0))
        for i in range(4):
            for p in 'AB':game.ingest(p,packet(seq=i+1),i*.05)
        self.assertTrue(game.automatic_setup(.15))
        self.assertTrue(all(game.ready(p) for p in 'AB'))
        game.start(.15)
        self.assertEqual(game.phase,'NAVIGATE')
        self.assertEqual(game.cleared,[0])
        saved=json.loads(json.dumps(game.calibration))
        self.assertFalse(game.automatic_setup(.15))
        self.assertEqual(game.calibration,saved)
        game.reset_calibration('A','colors')
        self.assertFalse(game.automatic_setup(.15))
        self.assertFalse(game.ready('A'))
        self.assertNotIn('red',game.calibration['A'])
        game.cancel_calibration('A')
        self.assertEqual(game.calibration,saved)

    def test_sensor_tasks_are_ignored_before_checkpoint_and_only_then_lift_remaining_fog(self):
        game=self.game(0)
        game.cleared=[0]
        for i in range(1,20):
            for p in 'AB':game.ingest(p,packet(seq=i+1,rgb=(48,48,4) if p=='A' else (0,0,0)),i*.05)
            game.tick(.05,i*.05)
        self.assertEqual(game.cleared,[0])
        self.assertEqual(game.done,{'A':False,'B':False})
        with self.assertRaises(ValueError):game.manual_confirm('A',0,.95)
        game.position={'x':275,'y':155};game.tick(.01,.95)
        self.assertEqual(game.phase,'COLOR_TASK')
        for i in range(20,29):
            for p in 'AB':game.ingest(p,packet(seq=i+1,rgb=(48,48,4) if p=='A' else (0,0,0)),i*.05)
            game.tick(.05,i*.05)
        self.assertEqual(game.phase,'REVEAL')
        self.assertEqual(game.cleared,[0,1,2])
        self.assertTrue(game.wait_neutral)
        self.assertGreater(game.reveal_until,1.4)
