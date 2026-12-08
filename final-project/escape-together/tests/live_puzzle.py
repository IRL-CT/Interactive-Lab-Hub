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
    def test_audio_automatically_sends_after_release_and_clears_on_role_swap(self):
        intent=self.p.perform('B',{'type':'record'},0)
        self.assertFalse(self.p.accept_audio('A',audio_packet(intent['captureId'])))
        self.p.perform('B',{'type':'stop'},0)
        self.assertEqual(self.p.recording,'UPLOADING')
        self.assertTrue(self.p.accept_audio('B',audio_packet(intent['captureId'])))
        clip=self.p.clip['id']
        self.assertEqual(self.p.recording,'SENT')
        self.assertIsNotNone(self.p.audio_for('A',clip));self.assertIsNotNone(self.p.audio_for('B',clip))
        self.assertEqual(self.p.snapshot('A',1,self.g,1)['publicState']['puzzle']['audioId'],clip)
        playback=self.p.perform('A',{'type':'play'},0)
        self.assertEqual(playback['type'],'audio_play');self.assertEqual(playback['clipId'],clip)
        self.assertEqual(self.p.playback['A']['state'],'STARTING')
        self.assertIsNone(self.p.snapshot('A',2,self.g,1)['privateState']['audioPlay'])
        self.p.opened.add(0);self.p.perform('A',{'type':'next_round'},0)
        self.assertIsNone(self.p.audio_for('A',clip));self.assertFalse(self.p.accept_audio('B',audio_packet(intent['captureId'])))
    def test_invalid_audio_errors_and_direct_speech_fallback(self):
        self.p.perform('B',{'type':'record'},0)
        self.assertFalse(self.p.accept_audio('B',{'type':'audio_clip','captureId':self.p.capture_id,'roundId':0,'data':'bad'}))
        self.assertEqual(self.p.recording,'ERROR')
        self.p.perform('B',{'type':'rerecord'},0)
        self.p.accept_audio('B',{'type':'audio_error','captureId':self.p.capture_id,'roundId':0,'error':'No USB mic'})
        self.assertIn('No USB mic',self.p.record_error)
        self.p.perform('A',{'type':'lock_edit','slot':0,'direction':'up'},0)
        self.assertEqual(self.p.slots[0],'circle')
    def test_qwiic_press_records_once_and_release_sends_without_axis_hold(self):
        def feed(now,seq,pressed):
            self.g.ingest('A',packet(seq),now)
            b=packet(seq);b['pttButton']=pressed;self.g.ingest('B',b,now)
        feed(1,2,False);self.p.joystick_actions(self.g,1)
        self.p.joystick_actions(self.g,1.05)
        feed(1.1,3,True);self.assertEqual(self.p.joystick_actions(self.g,1.1),[])
        actions=self.p.joystick_actions(self.g,1.15)
        self.assertEqual(actions,[('B',{'type':'record'},0)])
        intent=self.p.perform('B',actions[0][1],0)
        self.assertEqual(self.p.recording,'STARTING')
        self.assertEqual(self.p.joystick_actions(self.g,1.2),[])
        feed(1.3,4,False);self.p.joystick_actions(self.g,1.3)
        actions=self.p.joystick_actions(self.g,1.35)
        self.assertEqual(actions,[('B',{'type':'stop'},0)])
        self.p.perform('B',actions[0][1],0)
        self.assertEqual(self.p.recording,'UPLOADING')
        # A late microphone-ready message cannot undo a release during startup.
        self.p.accept_audio('B',{'type':'audio_status','captureId':intent['captureId'],'roundId':0,'device':'USB PnP'})
        self.assertEqual(self.p.recording,'UPLOADING')
        self.assertTrue(self.p.accept_audio('B',audio_packet(intent['captureId'])))
        self.assertEqual(self.p.recording,'SENT')
    def test_cancels_hold_on_direction_change_without_neutral(self):
        self.p.joystick_actions(self.g,1)
        self.p.menus['A']['focus']=3
        self.g.ingest('A',packet(2,y=100),1.05);self.p.joystick_actions(self.g,1.05)
        self.g.ingest('A',packet(3,x=900,y=500),1.2);self.p.joystick_actions(self.g,1.2)
        self.assertIsNone(self.p.menus['A']['held'])

    def test_pi_playback_status_is_bound_to_own_controller_and_play_id(self):
        capture=self.p.perform('B',{'type':'record'},0)
        self.p.accept_audio('B',audio_packet(capture['captureId']))
        intent=self.p.perform('A',{'type':'play'},0)
        packet={'roundId':0,'playId':intent['playId'],'clipId':intent['clipId'],'status':'PLAYING','device':'UACDemoV10'}
        self.assertFalse(self.p.accept_playback('B',packet))
        self.assertTrue(self.p.accept_playback('A',packet))
        state=self.p.snapshot('A',1,self.g,1)
        self.assertEqual(state['privateState']['piPlayback']['state'],'PLAYING')
        self.assertIsNone(state['privateState']['audioPlay'])
        self.assertEqual(self.p.perform('A',{'type':'play'},0)['type'],'audio_stop_playback')
        self.assertEqual(self.p.perform('B',{'type':'play'},0)['type'],'audio_play')
