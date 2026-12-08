import asyncio
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pi_audio import PiPlayback, playback_devices
from live_puzzle import audio_packet

LISTING='''card 0: vc4hdmi0 [vc4-hdmi-0], device 0: MAI PCM i2s-hifi-0 [MAI PCM i2s-hifi-0]
card 1: vc4hdmi1 [vc4-hdmi-1], device 0: MAI PCM i2s-hifi-0 [MAI PCM i2s-hifi-0]
card 4: UACDemoV10 [UACDemoV1.0], device 0: USB Audio [USB Audio]
'''

class PlaybackTests(unittest.IsolatedAsyncioTestCase):
    async def test_uacdemo_selected_and_recording_plays_on_pi_with_status(self):
        self.assertEqual(playback_devices(LISTING)[0][0],'plughw:4,0')
        self.assertEqual(playback_devices(LISTING.split('card 4:')[0]),[])
        messages=[]
        async def send(packet):messages.append(packet)
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'fake_aplay.py'
            script.write_text("import sys,wave\nif '-l' in sys.argv: print("+repr(LISTING)+")\nelse:\n with wave.open(sys.argv[-1],'rb') as w: assert w.getnframes()==16000\n")
            real=asyncio.create_subprocess_exec;arguments=[]
            async def fake(*args,**kwargs):
                arguments.append(args)
                return await real(sys.executable,str(script),*args[1:],**kwargs)
            player=PiPlayback(send)
            with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=fake):
                await player.command({'type':'audio_play','playId':'play-a','clipId':'clip-b','roundId':0,'data':audio_packet('unused')['data']})
                await player.task
            self.assertEqual([m['status'] for m in messages],['PLAYING','ENDED'])
            self.assertIn('plughw:4,0',arguments[1]);self.assertEqual(messages[-1]['playId'],'play-a')
            await player.close()

    async def test_missing_usb_speaker_reports_error_instead_of_using_hdmi(self):
        messages=[]
        async def send(packet):messages.append(packet)
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'no_usb.py';script.write_text('print('+repr(LISTING.split('card 4:')[0])+')')
            real=asyncio.create_subprocess_exec
            async def fake(*args,**kwargs):return await real(sys.executable,str(script),**kwargs)
            player=PiPlayback(send)
            with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=fake):
                await player.command({'type':'audio_play','playId':'missing','clipId':'clip','roundId':0,'data':audio_packet('unused')['data']})
                await player.task
            self.assertEqual(messages[-1]['status'],'ERROR');self.assertIn('USB speaker',messages[-1]['error'])
            await player.close()

    async def test_stop_cancels_the_playback_process(self):
        messages=[];started=asyncio.Event()
        async def send(packet):
            messages.append(packet)
            if packet['status']=='PLAYING':started.set()
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'hold_aplay.py';script.write_text("import sys,time\nif '-l' in sys.argv: print("+repr(LISTING)+")\nelse: time.sleep(10)\n")
            real=asyncio.create_subprocess_exec
            async def fake(*args,**kwargs):return await real(sys.executable,str(script),*args[1:],**kwargs)
            player=PiPlayback(send)
            with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=fake):
                await player.command({'type':'audio_play','playId':'stop-me','clipId':'clip','roundId':0,'data':audio_packet('unused')['data']})
                await asyncio.wait_for(started.wait(),2)
                await player.command({'type':'audio_stop_playback','playId':'stop-me'})
            self.assertEqual(messages[-1]['status'],'STOPPED');self.assertIsNone(player.process)
            await player.close()

    async def test_requested_volume_uses_correct_usb_playback_mixer_before_play(self):
        messages=[];arguments=[]
        async def send(packet): messages.append(packet)
        mixer="Simple mixer control 'Speaker',0\n  Capabilities: pvolume pswitch\nSimple mixer control 'Mic',0\n  Capabilities: cvolume cswitch\n"
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'fake_audio.py'
            script.write_text("import sys\nif '-l' in sys.argv: print("+repr(LISTING)+")\nelif 'scontents' in sys.argv: print("+repr(mixer)+")\n")
            real=asyncio.create_subprocess_exec
            async def fake(*args,**kwargs):
                arguments.append(args)
                return await real(sys.executable,str(script),*args[1:],**kwargs)
            player=PiPlayback(send)
            with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=fake):
                await player.command({'type':'audio_play','playId':'max-volume','clipId':'clip','roundId':0,'volume':100,'data':audio_packet('unused')['data']})
                await player.task
            self.assertIn(('amixer','-c','4','sset','Speaker,0','playback','100%','unmute'),arguments)
            self.assertFalse(any('Mic,0' in args for args in arguments))
            volume_index=next(i for i,args in enumerate(arguments) if 'sset' in args)
            play_index=next(i for i,args in enumerate(arguments) if args[0]=='aplay' and '-q' in args)
            self.assertLess(volume_index,play_index)
            self.assertEqual(messages[-1]['status'],'ENDED')
            await player.close()
