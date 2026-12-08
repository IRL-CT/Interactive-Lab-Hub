import asyncio
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pi_audio import PiRecorder, capture_devices
import base64

class AudioTests(unittest.IsolatedAsyncioTestCase):
    async def test_alsa_usb_selection_wav_transfer_and_capture_identity(self):
        messages=[]
        async def send(packet):messages.append(packet)
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'fake_arecord.py'
            script.write_text("""import sys,wave
if '-l' in sys.argv:
 print('card 2: w1080p [web cam 1080p], device 0: USB Audio [USB Audio]')
 print('card 3: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]')
else:
 with wave.open(sys.argv[-1],'wb') as w:
  w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\\0\\0'*16000)
""")
            real=asyncio.create_subprocess_exec
            arguments=[]
            async def fake(*args,**kwargs):
                arguments.append(args)
                return await real(sys.executable,str(script),*args[1:],**kwargs)
            recorder=PiRecorder(send)
            with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=fake):
                await recorder.command({'type':'audio_record','captureId':'capture-1','roundId':1})
                await recorder.task
            await recorder.close()
            self.assertIn('plughw:3,0',arguments[1]);self.assertIn('30',arguments[1])
            clip=next(m for m in messages if m['type']=='audio_clip')
            self.assertEqual(clip['captureId'],'capture-1');self.assertEqual(clip['roundId'],1)
            data=base64.b64decode(clip['data'])
            with wave.open(io.BytesIO(data),'rb') as w:self.assertEqual(w.getnframes(),16000)
    async def test_missing_arecord_reports_a_real_error(self):
        messages=[]
        async def send(packet):messages.append(packet)
        recorder=PiRecorder(send)
        with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=FileNotFoundError('arecord missing')):
            await recorder.command({'type':'audio_record','captureId':'missing','roundId':0})
            await recorder.task
        self.assertEqual(messages[0]['type'],'audio_error')
        self.assertIn('arecord missing',messages[0]['error'])

    async def test_release_during_device_discovery_stops_as_soon_as_capture_starts(self):
        messages=[]
        async def send(packet):messages.append(packet)
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'hold_arecord.py'
            script.write_text("""import sys,time,wave,signal
if '-l' in sys.argv:
 time.sleep(.1)
 print('card 3: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]')
else:
 state={'stop':False}
 def stop(*args):state['stop']=True
 signal.signal(signal.SIGINT,stop)
 with wave.open(sys.argv[-1],'wb') as w:
  w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
  while not state['stop']:
   w.writeframes(b'\\0\\0'*1600)
   time.sleep(.05)
""")
            real=asyncio.create_subprocess_exec
            async def fake(*args,**kwargs):return await real(sys.executable,str(script),*args[1:],**kwargs)
            recorder=PiRecorder(send)
            with patch('pi_audio.asyncio.create_subprocess_exec',side_effect=fake):
                await recorder.command({'type':'audio_record','captureId':'early-release','roundId':0})
                await recorder.command({'type':'audio_stop','captureId':'early-release','roundId':0})
                await asyncio.wait_for(recorder.task,3)
            await recorder.close()
            self.assertTrue(any(m['type']=='audio_clip' for m in messages),messages)
