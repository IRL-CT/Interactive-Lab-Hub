import base64
import io
from pathlib import Path
import struct
import sys
import unittest
import wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audio_wav import normalize_wav
from puzzle_game import Puzzle


def wav(frames=16000):
    out=io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\x01\x02'*frames)
    return out.getvalue()


class WavTests(unittest.TestCase):
    def test_stopped_recording_header_mismatch_is_normalized_without_adding_audio(self):
        original=wav()
        source=bytearray(original)
        # Reproduce an interrupted recorder with stale stream-length fields.
        struct.pack_into('<I',source,4,36+64000)
        struct.pack_into('<I',source,40,64000)
        with wave.open(io.BytesIO(source),'rb') as old:
            self.assertNotEqual(len(old.readframes(old.getnframes())),old.getnframes()*2)
        repaired=normalize_wav(bytes(source))
        self.assertEqual(repaired,original)
        p=Puzzle();p.active=True
        intent=p.perform('B',{'type':'record'},0);p.perform('B',{'type':'stop'},0)
        self.assertTrue(p.accept_audio('B',{'type':'audio_clip','captureId':intent['captureId'],'roundId':0,'data':base64.b64encode(source).decode()}))
        self.assertEqual(p.recording,'SENT');self.assertEqual(p.audio_for('A',p.clip['id']),original)

    def test_empty_short_odd_and_oversize_audio_are_not_fabricated(self):
        for data in [b'',wav(20),wav(480001)]:
            with self.assertRaises(ValueError):normalize_wav(data)
        source=wav()[:-1]
        with self.assertRaises(ValueError):normalize_wav(source)

    def test_normal_pcm_samples_are_preserved(self):
        data=wav(8000)
        self.assertEqual(normalize_wav(data),data)
