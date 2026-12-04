import base64
import io
import json
from pathlib import Path
import sys
import unittest
import wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from puzzle_game import Puzzle, ROUNDS, CHART
from game_server import Game
from live_game import GEOMETRY,REFS,packet


def audio_packet(capture,round_id=0):
    out=io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\0\0'*16000)
    return {'type':'audio_clip','captureId':capture,'roundId':round_id,'data':base64.b64encode(out.getvalue()).decode()}


class PuzzleTests(unittest.TestCase):
    def setUp(self):
        self.p=Puzzle();self.p.active=True;self.p.viewers={'A':1,'B':1}
        self.g=Game(GEOMETRY,{x:json.loads(json.dumps(REFS)) for x in 'AB'})
        for role in 'AB':self.g.ingest(role,packet(),1)
    def test_role_private_snapshots_two_locks_and_swapped_roles(self):
        a=self.p.snapshot('A',1,self.g,1);b=self.p.snapshot('B',2,self.g,1)
        self.assertNotIn('pictures',a['privateState']);self.assertNotIn('birdDirection',a['privateState'])
        self.assertNotIn('chart',b['privateState']);self.assertEqual(a['privateState']['role'],'decoder')
        self.assertNotIn('slots',b['privateState'])
        for round_id in (0,1):
            data=ROUNDS[round_id];decoder='A' if data['speaker']=='B' else 'B'
            with self.assertRaises(ValueError):self.p.perform(data['speaker'],{'type':'lock_edit','slot':0,'direction':'up'},round_id)
            pics=data['pictures'][::-1] if data['bird']=='left' else data['pictures']
            for i,picture in enumerate(pics):
                while self.p.slots[i]!=CHART[picture]:self.p.perform(decoder,{'type':'lock_edit','slot':i,'direction':'up'},round_id)
            self.p.perform(decoder,{'type':'lock_submit'},round_id)
            self.assertIn(round_id,self.p.opened)
            if round_id==0:
                old_token=self.p.round_token;self.p.perform('A',{'type':'next_round'},0)
                self.assertNotEqual(self.p.round_token,old_token);self.assertEqual(self.p.role('A'),'speaker');self.assertEqual(self.p.slots,[None]*3)
                with self.assertRaises(ValueError):self.p.perform('A',{'type':'record'},0)
        self.assertTrue(self.p.done)
        self.assertEqual(self.p.snapshot('A',10,self.g,1)['level'],'COMPLETE')
    def test_audio_requires_own_speaker_round_preview_send_and_clears_on_role_swap(self):
        intent=self.p.perform('B',{'type':'record'},0)
        self.assertFalse(self.p.accept_audio('A',audio_packet(intent['captureId'])))
        self.assertTrue(self.p.accept_audio('B',audio_packet(intent['captureId'])))
        clip=self.p.clip['id']
        self.assertIsNone(self.p.audio_for('A',clip));self.assertIsNotNone(self.p.audio_for('B',clip))
        self.assertIsNone(self.p.snapshot('A',1,self.g,1)['publicState']['puzzle']['audioId'])
        with self.assertRaises(ValueError):self.p.perform('B',{'type':'send'},0)
        self.p.perform('B',{'type':'preview'},0);self.p.perform('B',{'type':'send'},0)
        self.assertIsNotNone(self.p.audio_for('A',clip))
        self.p.perform('A',{'type':'play'},0)
        self.assertEqual(self.p.play_events['A']['id'],clip)
        self.p.opened.add(0);self.p.perform('A',{'type':'next_round'},0)
        self.assertIsNone(self.p.audio_for('A',clip));self.assertFalse(self.p.accept_audio('B',audio_packet(intent['captureId'])))
    def test_invalid_audio_errors_and_direct_speech_fallback(self):
        self.p.perform('B',{'type':'record'},0)
        self.assertFalse(self.p.accept_audio('B',{'type':'audio_clip','captureId':self.p.capture_id,'roundId':0,'data':'bad'}))
        self.assertEqual(self.p.recording,'ERROR')
        self.p.perform('B',{'type':'rerecord'},0)
        self.p.accept_audio('B',{'type':'audio_error','captureId':self.p.capture_id,'roundId':0,'error':'No USB mic'})
        self.assertIn('describe',self.p.feedback)
        self.p.perform('A',{'type':'lock_edit','slot':0,'direction':'up'},0)
        self.assertEqual(self.p.slots[0],'circle')
    def test_hardware_neutral_rearm_hold_and_disconnect(self):
        self.p.joystick_actions(self.g,1)
        # A is decoder: UP cycles one dial exactly once until neutral.
        self.g.ingest('A',packet(2,y=900),1.05)
        actions=self.p.joystick_actions(self.g,1.05)
        self.assertEqual(actions[0][1],{'type':'lock_edit','slot':0,'direction':'up'})
        self.assertEqual(self.p.joystick_actions(self.g,1.1),[])
        self.g.ingest('B',packet(2,y=100),1.1)
        self.assertEqual(self.p.joystick_actions(self.g,1.1),[])
        for seq,now in enumerate([1.4,1.7,1.91],3):
            self.g.ingest('A',packet(seq,y=900),now);self.g.ingest('B',packet(seq,y=100),now)
            actions=self.p.joystick_actions(self.g,now)
        self.assertTrue(any(p=='B' and a['type']=='record' for p,a,r in actions))
        self.p.viewers['A']=0
        self.assertEqual(self.p.joystick_actions(self.g,2),[])
        self.assertFalse(self.p.menus['B']['armed'])
    def test_cancels_hold_on_direction_change_without_neutral(self):
        self.p.joystick_actions(self.g,1)
        self.g.ingest('B',packet(2,y=100),1.05);self.p.joystick_actions(self.g,1.05)
        self.g.ingest('B',packet(3,x=900,y=500),1.2);self.p.joystick_actions(self.g,1.2)
        self.assertIsNone(self.p.menus['B']['held'])
