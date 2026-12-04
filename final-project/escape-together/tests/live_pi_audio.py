import asyncio
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pi_audio import PiRecorder
import base64

class AudioTests(unittest.IsolatedAsyncioTestCase):
    async def test_alsa_usb_selection_wav_transfer_and_capture_identity(self):
        messages=[]
        async def send(packet):messages.append(packet)
        with tempfile.TemporaryDirectory() as directory:
            script=Path(directory)/'fake_arecord.py'
            script.write_text("""import sys,wave
if '-l' in sys.argv:
 print('card 2: Device [USB PnP Sound Device], device 0: USB Audio [USB Audio]')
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
            self.assertIn('plughw:2,0',arguments[1]);self.assertIn('12',arguments[1])
            self.assertEqual(messages[0]['captureId'],'capture-1');self.assertEqual(messages[0]['roundId'],1)
            data=base64.b64decode(messages[0]['data'])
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
