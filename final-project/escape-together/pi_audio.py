"""Bounded USB microphone recordings via ALSA; no new Python dependencies."""
import asyncio
import base64
from pathlib import Path
import re
import signal
import tempfile


class PiRecorder:
    def __init__(self, send):
        self.send=send
        self.process=None
        self.task=None
        self.capture_id=None
        self.closed=False

    async def command(self, packet):
        kind=packet.get('type')
        if kind=='audio_record':
            if self.task and not self.task.done():
                await self.send({'type':'audio_error','captureId':packet.get('captureId'),'roundId':packet.get('roundId'),'error':'Microphone already recording. Stop it before recording again.'})
                return
            self.capture_id=packet.get('captureId')
            self.task=asyncio.create_task(self.record(packet))
        elif kind=='audio_stop' and packet.get('captureId')==self.capture_id:
            if self.process and self.process.returncode is None:
                try:
                    self.process.send_signal(signal.SIGINT)
                except ProcessLookupError:
                    pass

    async def record(self, packet):
        identity={k:packet.get(k) for k in ('captureId','roundId')}
        try:
            listing=await asyncio.create_subprocess_exec('arecord','-l',stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            listing_out,_=await asyncio.wait_for(listing.communicate(),5)
            cards=re.findall(r'card (\d+):.*?device (\d+):[^\n]*',listing_out.decode(errors='replace'))
            usb=re.findall(r'card (\d+):[^\n]*USB[^\n]*device (\d+):',listing_out.decode(errors='replace'),re.I)
            selected=(usb or cards)
            if not selected:
                raise RuntimeError('No capture device found. Connect the USB microphone to this Pi.')
            card,device=selected[0]
            with tempfile.TemporaryDirectory(prefix='escape-audio-') as directory:
                path=Path(directory)/'voice.wav'
                self.process=await asyncio.create_subprocess_exec('arecord','-q','-D',f'plughw:{card},{device}',
                    '-f','S16_LE','-r','16000','-c','1','-t','wav','-d','12',str(path),
                    stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
                _,error=await asyncio.wait_for(self.process.communicate(),15)
                if not path.exists() or path.stat().st_size<3244:
                    raise RuntimeError(error.decode(errors='replace')[:180] or 'Recording was empty. Try again and speak before stopping.')
                data=path.read_bytes()
                if len(data)>410000:
                    raise RuntimeError('Recording exceeded the audio size limit.')
                if not self.closed:
                    await self.send({'type':'audio_clip',**identity,'data':base64.b64encode(data).decode()})
        except (OSError,RuntimeError,TimeoutError) as exc:
            if not self.closed:
                await self.send({'type':'audio_error',**identity,'error':str(exc)[:220]})
        finally:
            if self.process and self.process.returncode is None:
                try:
                    self.process.kill()
                except ProcessLookupError:
                    pass
                await self.process.wait()
            self.process=None

    async def close(self):
        self.closed=True
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
