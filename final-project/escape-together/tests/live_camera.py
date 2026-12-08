import json
import math
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from face_challenge import FaceChallenge, FACE_ROUNDS
from game_server import Game
from live_game import GEOMETRY, REFS, packet, arrive_checkpoint


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.face = FaceChallenge({'A': {'closed': .1, 'open': 1.1}, 'B': {'closed': .02, 'open': .42}})
        self.face.active = True

    def feed(self, now, a=.65, b=.2):
        for p,v in [('A',a),('B',b)]:
            self.face.ingest(p, {'valid': True, 'value': v, 'ageMs': 0, 'status':'Tracking', 'preview': 'YWJj' if p=='A' else 'ZGVm'}, now)

    def test_both_fresh_calibrated_players_must_match_together(self):
        for i in range(30):
            self.feed(i*.05)
            self.face.tick(.05, i*.05, {'A':1,'B':0})
        self.assertFalse(self.face.done)
        for i in range(30,60):
            self.feed(i*.05)
            self.face.tick(.05, i*.05, {'A':1,'B':1})
        self.assertTrue(self.face.round_done)
        self.assertTrue(self.face.done)
        self.assertFalse(self.face.active)

    def test_only_original_face_completes_and_keeps_calibration(self):
        original=json.loads(json.dumps(self.face.calibration))
        now=0
        for index,info in enumerate(FACE_ROUNDS):
            self.assertEqual(self.face.round_index,index)
            for _ in range(25):
                now+=.05
                self.feed(now,a=.1+info['A'],b=.02+info['B']*.4)
                self.face.tick(.05,now,{'A':1,'B':1})
            self.assertTrue(self.face.round_done)
            self.assertEqual(self.face.done,index==len(FACE_ROUNDS)-1)
            state=self.face.snapshot('A',now,{'A':1,'B':1})
            self.assertEqual(state['roundCount'],1)
            self.assertEqual(state['face']['mode'],info['mode'])
            # Continued camera input cannot skip to the next portrait.
            self.face.tick(10,now,{'A':1,'B':1})
            self.assertEqual(self.face.round_index,index)
            if index<len(FACE_ROUNDS)-1:
                with self.assertRaises(ValueError):self.face.next_round(index+1)
                self.face.next_round(index)
                self.assertEqual(self.face.hold,0)
        with self.assertRaises(ValueError):self.face.next_round(0)
        self.face.reset()
        self.assertEqual(self.face.round_index,0)
        self.assertFalse(self.face.round_done)
        self.assertFalse(self.face.done)
        self.assertEqual(self.face.calibration,original)

    def test_disconnect_and_wrong_pose_reset_hold(self):
        self.feed(1)
        self.face.tick(.05,1,{'A':1,'B':1})
        self.assertGreater(self.face.hold,0)
        self.face.tick(.05,2,{'A':1,'B':1})
        self.assertEqual(self.face.hold,0)
        self.feed(3,a=.1)
        self.face.tick(.05,3,{'A':1,'B':1})
        self.assertEqual(self.face.hold,0)

    def test_preview_is_role_private_and_invalid_input_rejected(self):
        self.feed(1)
        a = self.face.snapshot('A',1,{'A':1,'B':1})
        self.assertEqual(a['preview'],'YWJj')
        self.assertNotIn('ZGVm',json.dumps(a))
        self.face.ingest('A',{'valid':True,'value':float('nan'),'ageMs':0},1)
        self.assertFalse(self.face.fresh('A',1))
        self.face.ingest('A',{'valid':True,'value':.5,'ageMs':5000},1)
        self.assertFalse(self.face.fresh('A',1))

    def test_calibration_rejects_small_range_and_clears_open_after_closed(self):
        self.face.calibration['A'] = {}
        for i in range(6): self.feed(1+i*.05,a=.1)
        self.face.capture('A','closed',1.3)
        with self.assertRaises(ValueError): self.face.capture('A','open',1.3)
        self.face.history['A'].clear()
        for i in range(6): self.feed(2+i*.05,a=1)
        self.face.capture('A','open',2.3)
        self.assertTrue(self.face.ready('A'))
        self.face.capture('A','closed',2.3)
        self.assertFalse(self.face.ready('A'))

    def test_short_uncertain_color_gap_freezes_without_false_unlock(self):
        game=Game(GEOMETRY,{p:json.loads(json.dumps(REFS)) for p in 'AB'})
        game.views={'A':1,'B':1}
        for p in 'AB': game.ingest(p,packet(rgb=(80,10,10) if p=='A' else (10,10,80)),0)
        game.start(0)
        arrive_checkpoint(game,0)
        for i in range(1,5): game.tick(.05,i*.05)
        self.assertAlmostEqual(game.holds['A'],.2)
        game.ingest('A',packet(2,rgb=(50,50,50)),.21)
        game.tick(.05,.21)
        self.assertAlmostEqual(game.holds['A'],.2)
        self.assertFalse(game.done['A'])
        for i in range(1,5): game.tick(.05,.21+i*.05)
        self.assertEqual(game.holds['A'],0)
        game.ingest('A',packet(3,rgb=(10,10,80)),.42)
        game.tick(.05,.42)
        self.assertEqual(game.holds['A'],0)

if __name__=='__main__': unittest.main()
