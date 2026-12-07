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
from audio_wav import normalize_wav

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
                        data=normalize_wav(data)
                    except ValueError as exc:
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


def playback_devices(listing):
    devices=[]
    for line in listing.splitlines():
        match=re.search(r'card (\d+):.*?device (\d+):',line)
        if not match:
            continue
        text=line.lower()
        if 'usb' not in text and 'uacdemo' not in text:
            continue
        card,device=match.groups()
        name=line.split(':',1)[1].split(', device',1)[0].strip()
        devices.append((0 if 'uacdemo' in text else 1,f'plughw:{card},{device}',name))
    return [(device,name) for rank,device,name in sorted(devices,key=lambda d:d[0])]


class PiPlayback:
    def __init__(self,send):
        self.send=send
        self.task=None
        self.process=None
        self.identity=None
        self.closed=False

    async def stop(self,notify=True):
        identity=self.identity
        if self.task and not self.task.done():
            self.task.cancel()
            await asyncio.gather(self.task,return_exceptions=True)
        self.task=None
        if notify and identity and not self.closed:
            await self.send({'type':'audio_play_status',**identity,'status':'STOPPED'})
        self.identity=None

    async def command(self,packet):
        if packet.get('type')=='audio_stop_playback':
            if not packet.get('playId') or (self.identity and packet['playId']==self.identity.get('playId')):
                await self.stop()
            return
        if packet.get('type')!='audio_play':
            return
        await self.stop()
        self.identity={k:packet.get(k) for k in ('playId','clipId','roundId')}
        self.task=asyncio.create_task(self.play(packet,dict(self.identity)))

    async def volume_for_device(self, device, percent):
        """Set playback mixers only; leave microphone capture gain unchanged."""
        if type(percent) is not int or not 0 <= percent <= 100:
            raise ValueError('Speaker volume must be an integer from 0 to 100.')
        card = device.split(':',1)[1].split(',',1)[0]
        try:
            listing = await asyncio.create_subprocess_exec('amixer','-c',card,'scontents',
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            output,_ = await asyncio.wait_for(listing.communicate(),3)
            changed = False
            for block in re.split(r"(?=Simple mixer control ')",output.decode(errors='replace')):
                match = re.match(r"Simple mixer control '([^']+)',(\d+)",block)
                if not match or not re.search(r'Capabilities:.*\bpvolume\b',block):
                    continue
                name,index = match.groups()
                command = ['amixer','-c',card,'sset',name+','+index,'playback',str(percent)+'%']
                if re.search(r'Capabilities:.*\bpswitch\b',block):
                    command.append('unmute')
                process = await asyncio.create_subprocess_exec(*command,
                    stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
                await asyncio.wait_for(process.communicate(),3)
                changed = changed or process.returncode == 0
            return changed
        except (OSError,TimeoutError):
            # USB devices with no hardware mixer must still be able to play audio.
            return False

    async def set_volume(self, percent):
        try:
            listing = await asyncio.create_subprocess_exec('aplay','-l',
                stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            output,_ = await asyncio.wait_for(listing.communicate(),5)
            for device,_ in playback_devices(output.decode(errors='replace')):
                await self.volume_for_device(device,percent)
        except (OSError,TimeoutError):
            pass

    async def play(self,packet,identity):
        try:
            encoded=packet.get('data')
            if not isinstance(encoded,str) or len(encoded)>1400000:
                raise ValueError('Playback recording is too large or missing.')
            data=normalize_wav(base64.b64decode(encoded,validate=True))
            listing=await asyncio.create_subprocess_exec('aplay','-l',stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.PIPE)
            output,error=await asyncio.wait_for(listing.communicate(),5)
            devices=playback_devices(output.decode(errors='replace'))
            if not devices:
                raise RuntimeError(error.decode(errors='replace')[:180] or 'No USB speaker found. Connect the UACDemo USB speaker to this Pi.')
            errors=[]
            with tempfile.TemporaryDirectory(prefix='escape-playback-') as directory:
                path=Path(directory)/'partner.wav';path.write_bytes(data)
                for device,name in devices:
                    if packet.get('volume') is not None:
                        await self.volume_for_device(device,packet['volume'])
                    self.process=await asyncio.create_subprocess_exec('aplay','-q','-D',device,str(path),stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.PIPE)
                    await self.send({'type':'audio_play_status',**identity,'status':'PLAYING','device':name})
                    _,error=await asyncio.wait_for(self.process.communicate(),35)
                    if self.process.returncode==0:
                        await self.send({'type':'audio_play_status',**identity,'status':'ENDED','device':name})
                        return
                    errors.append(name+': '+error.decode(errors='replace').strip()[:180])
                    self.process=None
            raise RuntimeError(' | '.join(errors) or 'USB speaker playback failed.')
        except (OSError,RuntimeError,ValueError,TimeoutError) as exc:
            if not self.closed:
                await self.send({'type':'audio_play_status',**identity,'status':'ERROR','error':(str(exc) or 'USB speaker playback timed out.')[:500]})
        finally:
            if self.process and self.process.returncode is None:
                try:self.process.kill()
                except ProcessLookupError:pass
                await self.process.wait()
            self.process=None

    async def close(self):
        self.closed=True
        await self.stop(notify=False)
