import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from puzzle_game import Puzzle,ROUNDS,CHART
from game_server import Game
from live_game import GEOMETRY,REFS,packet
from live_puzzle import audio_packet

class ConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.p=Puzzle();self.p.active=True;self.p.viewers={'A':1,'B':1}
        self.g=Game(GEOMETRY,{p:json.loads(json.dumps(REFS)) for p in 'AB'})
    def feed(self,now,seq,button=False,x=500):
        for p in 'AB':
            data=packet(seq,x=x if self.p.role(p)=='decoder' else 500)
            data['pttButton']=button if p=='A' else False
            self.g.ingest(p,data,now)
    def solution(self):
        r=ROUNDS[self.p.round];pictures=r['pictures'][::-1] if r['bird']=='left' else r['pictures']
        return [CHART[p] for p in pictures]
    def test_correct_symbols_unlock_automatically_after_centering_in_both_rounds(self):
        for round_id in (0,1):
            self.p.slots=self.solution()
            start=1+round_id*2
            self.feed(start,1+round_id*10);self.assertEqual(self.p.joystick_actions(self.g,start),[])
            self.feed(start+.3,2+round_id*10);self.assertEqual(self.p.joystick_actions(self.g,start+.3),[])
            self.feed(start+.55,3+round_id*10);actions=self.p.joystick_actions(self.g,start+.55)
            decoder='A' if round_id==0 else 'B'
            self.assertEqual(actions,[(decoder,{'type':'lock_submit'},round_id)])
            self.p.perform(*actions[0]);self.assertIn(round_id,self.p.opened)
            if round_id==0:self.p.perform('A',{'type':'next_round'},0)
        self.assertTrue(self.p.done)
    def test_wrong_symbols_stale_data_and_tilted_stick_never_auto_unlock(self):
        self.feed(1,1);self.p.slots=['star']*3
        self.assertEqual(self.p.joystick_actions(self.g,1),[])
        self.p.slots=self.solution();self.feed(1.1,2,x=900)
        self.p.joystick_actions(self.g,1.1);self.assertIsNone(self.p.auto_match_since)
        self.feed(2,3);self.p.joystick_actions(self.g,2)
        self.assertEqual(self.p.joystick_actions(self.g,3),[]);self.assertIsNone(self.p.auto_match_since)
        self.assertFalse(self.p.done)
    def test_decoder_qwiic_confirms_play_once_then_continues_after_unlock(self):
        self.feed(1,1);capture=self.p.perform('B',{'type':'record'},0)
        self.p.accept_audio('B',audio_packet(capture['captureId']))
        self.p.menus['A']['focus']=3
        self.p.joystick_actions(self.g,1);self.p.joystick_actions(self.g,1.05)
        self.feed(1.1,2,True);self.p.joystick_actions(self.g,1.1)
        actions=self.p.joystick_actions(self.g,1.16)
        self.assertEqual(actions,[('A',{'type':'play'},0)])
        self.assertEqual(self.p.joystick_actions(self.g,1.2),[])
        self.feed(1.25,3,False);self.p.joystick_actions(self.g,1.25);self.p.joystick_actions(self.g,1.31)
        self.p.opened.add(0)
        self.feed(1.4,4,True);self.p.joystick_actions(self.g,1.4)
        self.assertEqual(self.p.joystick_actions(self.g,1.46),[('A',{'type':'next_round'},0)])
    def test_decoder_button_submits_filled_dials_and_retains_wrong_symbols(self):
        self.p.slots=['star']*3
        self.feed(1,1);self.p.joystick_actions(self.g,1);self.p.joystick_actions(self.g,1.05)
        self.feed(1.1,2,True);self.p.joystick_actions(self.g,1.1)
        action=self.p.joystick_actions(self.g,1.16)[0]
        self.assertEqual(action,('A',{'type':'lock_submit'},0))
        self.p.perform(*action)
        self.assertEqual(self.p.slots,['star']*3);self.assertEqual(self.p.opened,set())
