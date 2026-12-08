"""Physical cue must describe the next action that a button press really performs."""
import json
import unittest
from sensor_server import ButtonLight
from puzzle_game import Puzzle
from game_server import Game
from live_game import GEOMETRY,REFS,packet
from live_puzzle import audio_packet

class ButtonGuidanceTests(unittest.TestCase):
    def test_led_modes_are_supported_and_not_rewritten_each_tick(self):
        class Button:
            def __init__(self):self.calls=[]
            def LED_config(self,*args):self.calls.append(('pulse',args))
            def LED_on(self,*args):self.calls.append(('solid',args))
            def LED_off(self):self.calls.append(('off',()))
        button=Button();light=ButtonLight(button)
        self.assertTrue(light.set('pulse'));self.assertFalse(light.set('pulse'))
        light.set('solid');light.set('off')
        self.assertEqual(button.calls,[('pulse',(180,1200,300,5)),('solid',(220,)),('off',())])
        self.assertFalse(ButtonLight(None).set('pulse'))
        self.assertFalse(ButtonLight(object()).set('pulse'))
        with self.assertRaises(ValueError):light.set('blink-fast')

    def test_refresh_reasserts_a_cached_mode_and_failed_write_can_retry(self):
        class Button:
            def __init__(self): self.calls=0
            def LED_config(self,*args):
                self.calls+=1
                if self.calls==1: raise OSError('temporary bus error')
        button=Button();light=ButtonLight(button)
        self.assertFalse(light.set('pulse'))
        self.assertTrue(light.set('pulse'))
        self.assertFalse(light.set('pulse'))
        self.assertTrue(light.set('pulse',force=True))
        self.assertEqual(button.calls,3)

    def test_speaker_and_listener_cues_follow_actual_audio_and_button_state(self):
        game=Game(GEOMETRY,{p:json.loads(json.dumps(REFS)) for p in 'AB'})
        puzzle=Puzzle();puzzle.active=True;puzzle.viewers={'A':1,'B':1}
        def feed(now,seq,pressed=False):
            for p in 'AB':
                data=packet(seq);data['pttButton']=pressed if p=='A' else False
                game.ingest(p,data,now)
        feed(1,1)
        self.assertEqual(puzzle.button_cue('B',game,1)[0],'pulse')
        self.assertEqual(puzzle.button_cue('A',game,1)[0],'off')
        capture=puzzle.perform('B',{'type':'record'},0)
        self.assertEqual(puzzle.button_cue('B',game,1)[0],'solid')
        puzzle.accept_audio('B',audio_packet(capture['captureId']))
        self.assertEqual(puzzle.button_cue('A',game,1)[0],'pulse')
        # New audio is playable with the physical button even while a dial is focused.
        self.assertEqual(puzzle.menus['A']['focus'],0)
        puzzle.joystick_actions(game,1);puzzle.joystick_actions(game,1.05)
        feed(1.1,2,True);puzzle.joystick_actions(game,1.1)
        actions=puzzle.joystick_actions(game,1.16)
        self.assertEqual(actions,[('A',{'type':'play'},0)])
        intent=puzzle.perform(*actions[0])
        puzzle.accept_playback('A',{'type':'audio_play_status','playId':intent['playId'],'clipId':intent['clipId'],'roundId':0,'status':'ENDED'})
        self.assertTrue(puzzle.heard['A'])
        self.assertEqual(puzzle.button_cue('A',game,1.16)[0],'off')
        snap=puzzle.snapshot('A',1,game,1.16)
        self.assertIn('Tilt',snap['privateState']['buttonHint'])
        self.assertNotIn('pictures',snap['privateState'])
        self.assertEqual(puzzle.button_cue('A',game,5)[0],'off')
        puzzle.perform('B',{'type':'record'},0)
        self.assertFalse(puzzle.heard['A'])
