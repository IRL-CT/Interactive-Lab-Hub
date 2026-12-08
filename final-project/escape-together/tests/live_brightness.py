import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from game_server import Game
from live_game import GEOMETRY,REFS,packet,arrive_checkpoint

class BrightnessTests(unittest.TestCase):
    def setUp(self):
        self.game=Game(GEOMETRY,{p:json.loads(json.dumps(REFS)) for p in 'AB'})
        self.game.views={'A':1,'B':1}
    def feed(self,now,seq,clear,rgb=(48,48,4)):
        self.game.ingest('A',packet(seq,rgb),now)
        b=packet(seq,(0,0,0));b['colorRaw']['clear']=clear
        self.game.ingest('B',b,now)
    def test_b_reads_only_clear_and_rejects_stale_midrange_saturated(self):
        for i,(clear,result) in enumerate([(100,'bright'),(0,'dark'),(50,None),(65535,None)]):
            self.feed(i,i+1,clear)
            self.assertEqual(self.game.detected('B',i),result)
        self.assertIsNone(self.game.detected('B',5))
    def test_b_does_not_need_any_rgb_color_references(self):
        for kind in ['red','yellow','blue','empty']:self.game.calibration['B'].pop(kind)
        self.assertTrue(self.game.ready('B'))
        self.game.calibration['B'].pop('bright')
        self.assertFalse(self.game.ready('B'))
    def test_one_cooperative_scan_requires_yellow_and_covered_light(self):
        self.feed(0,1,100);self.game.start(0);arrive_checkpoint(self.game,0)
        for i in range(1,9):self.feed(i*.05,i+1,100);self.game.tick(.05,i*.05)
        self.assertTrue(self.game.done['A']);self.assertFalse(self.game.done['B'])
        self.assertEqual(self.game.cleared,[0])
        for i in range(10,18):self.feed(i*.05,i+1,0);self.game.tick(.05,i*.05)
        self.assertEqual(self.game.cleared,[0,1,2])
        self.game.phase='NAVIGATE';self.game.wait_neutral=False
        self.game.position={'x':275,'y':155};self.game.tick(.01,.85)
        self.assertEqual(self.game.gate,0)
        self.assertEqual(self.game.checkpoint,1)
        self.assertEqual(self.game.phase,'NAVIGATE')
    def test_red_does_not_pass_yellow_task_even_when_partner_covers_light(self):
        self.feed(0,1,0,(80,10,10));self.game.start(0);arrive_checkpoint(self.game,0)
        for i in range(1,9):self.feed(i*.05,i+1,0,(80,10,10));self.game.tick(.05,i*.05)
        self.assertFalse(self.game.done['A'])
        self.assertTrue(self.game.done['B'])
        self.assertEqual(self.game.cleared,[0])
        for i in range(10,18):self.feed(i*.05,i+1,0,(48,48,4));self.game.tick(.05,i*.05)
        self.assertEqual(self.game.cleared,[0,1,2])

    def test_b_recalibration_preserves_progress_and_cancel_restores_light_refs(self):
        self.feed(1,1,100);self.game.start(1)
        self.game.cleared=[0];self.game.position={'x':200,'y':200}
        self.game.reset_calibration('B','colors')
        self.assertNotIn('bright',self.game.calibration['B']);self.assertIn('neutral',self.game.calibration['B'])
        self.assertEqual(self.game.cleared,[0]);self.assertEqual(self.game.position,{'x':200,'y':200})
        self.game.cancel_calibration('B');self.assertTrue(self.game.ready('B'))
    def test_capture_accepts_zero_dark_and_rejects_small_contrast(self):
        self.game.calibration['B'].pop('bright');self.game.calibration['B'].pop('dark')
        for i in range(4):self.feed(1+i*.05,i+1,100)
        self.game.capture('B','bright',1.16)
        self.game.history['B'].clear()
        for i in range(4):self.feed(2+i*.05,i+5,90)
        with self.assertRaises(ValueError):self.game.capture('B','dark',2.16)
        self.game.history['B'].clear()
        for i in range(4):self.feed(3+i*.05,i+9,0)
        self.game.capture('B','dark',3.16)
        self.assertEqual(self.game.calibration['B']['dark'],0)
        with self.assertRaises(ValueError):self.game.capture('A','dark',3.16)
