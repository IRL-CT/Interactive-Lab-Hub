"""Push-to-talk USB microphone capture. Release stops and uploads automatically."""
import asyncio
import base64
import io
from pathlib import Path
import re
import signal
import tempfile
import time
import wave

MAX_SECONDS=30


def capture_devices(listing):
    devices=[]
    for line in listing.splitlines():
        match=re.search(r'card (\d+):.*?device (\d+):',line)
        if not match:
            continue
        card,device=match.groups()
        name=line.split(':',1)[1].split(', device',1)[0].strip()
        text=line.lower()
        rank=0 if 'pnp' in text or 'microphone' in text else 2 if any(k in text for k in ('web cam','webcam','1080p','camera')) else 1
        devices.append((rank,f'plughw:{card},{device}',name))
    return [(device,name) for rank,device,name in sorted(devices,key=lambda d:d[0])]


class PiRecorder:
    def __init__(self,send):
        self.send=send
        self.process=None
        self.task=None
        self.capture_id=None
        self.closed=False
        self.stop_requested=False
        self.stop_sent=False
        self.started_at=0

    async def stop(self):
        self.stop_requested=True
        proc=self.process
        if proc and proc.returncode is None and not self.stop_sent:
            self.stop_sent=True
            # Honor release during ALSA startup without making an empty clip.
            await asyncio.sleep(max(0,.2-(time.monotonic()-self.started_at)))
            if proc.returncode is None:
                try:
                    proc.send_signal(signal.SIGINT)
                except ProcessLookupError:
                    pass

    async def command(self,packet):
        if packet.get('type')=='audio_record':
            if self.task and not self.task.done():
                await self.send({'type':'audio_error','captureId':packet.get('captureId'),'roundId':packet.get('roundId'),'error':'Microphone still finishing the previous message. Wait for Sent, then press again.'})
                return
            self.capture_id=packet.get('captureId')
            self.stop_requested=False
            self.stop_sent=False
            self.task=asyncio.create_task(self.record(packet))
        elif packet.get('type')=='audio_stop' and packet.get('captureId')==self.capture_id:
            await self.stop()

    async def record(self,packet):
        identity={k:packet.get(k) for k in ('captureId','roundId')}
        try:
            listing=await asyncio.create_subprocess_exec('arecord','-l',stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            output,listing_error=await asyncio.wait_for(listing.communicate(),5)
            devices=capture_devices(output.decode(errors='replace'))
            if not devices:
                raise RuntimeError(listing_error.decode(errors='replace')[:180] or 'No microphone found. Connect the USB PnP microphone to this Pi.')
            errors=[]
            with tempfile.TemporaryDirectory(prefix='escape-audio-') as directory:
                for index,(device,name) in enumerate(devices):
                    path=Path(directory)/f'voice-{index}.wav'
                    self.stop_sent=False
                    self.process=await asyncio.create_subprocess_exec('arecord','-q','-D',device,
                        '-f','S16_LE','-r','16000','-c','1','-t','wav','-d',str(MAX_SECONDS),str(path),
                        stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
                    self.started_at=time.monotonic()
                    await self.send({'type':'audio_status',**identity,'status':'recording','device':name})
                    if self.stop_requested:
                        await self.stop()
                    _,error=await asyncio.wait_for(self.process.communicate(),MAX_SECONDS+3)
                    data=path.read_bytes() if path.exists() else b''
                    try:
                        with wave.open(io.BytesIO(data),'rb') as stream:
                            if (stream.getnchannels()!=1 or stream.getsampwidth()!=2 or stream.getframerate()!=16000
                                    or not 1600<=stream.getnframes()<=MAX_SECONDS*16000):
                                raise ValueError('Recording empty or too short. Hold the button while speaking for at least half a second.')
                    except (wave.Error,EOFError,ValueError) as exc:
                        detail=error.decode(errors='replace').strip()[:140] or str(exc)
                        errors.append(f'{name}: {detail}')
                        self.process=None
                        continue
                    if len(data)>1_000_000:
                        raise RuntimeError('Recording exceeds 30 seconds. Try a shorter message.')
                    if not self.closed:
                        await self.send({'type':'audio_clip',**identity,'device':name,'data':base64.b64encode(data).decode()})
                    return
            raise RuntimeError(' | '.join(errors)[:500] or 'Could not record from any microphone.')
        except (OSError,RuntimeError,TimeoutError) as exc:
            if not self.closed:
                await self.send({'type':'audio_error',**identity,'error':(str(exc) or 'Microphone timed out. Release the button, check the USB connection, and try again.')[:500]})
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
