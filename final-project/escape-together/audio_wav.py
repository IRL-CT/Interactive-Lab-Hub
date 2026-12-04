"""Normalize captured PCM WAV using actual sample bytes, not a recorder's header count."""
import io
import wave

MAX_SECONDS=30
MAX_FRAMES=16000*MAX_SECONDS


def normalize_wav(data):
    if not isinstance(data,bytes) or len(data)>1_000_000:
        raise ValueError('Recording data exceeds the 30-second limit.')
    try:
        with wave.open(io.BytesIO(data),'rb') as source:
            channels,width,rate=source.getnchannels(),source.getsampwidth(),source.getframerate()
            if (channels,width,rate)!=(1,2,16000):
                raise ValueError(f'Microphone format is {channels} channel(s), {width*8}-bit, {rate} Hz; expected mono 16-bit 16000 Hz.')
            pcm=source.readframes(MAX_FRAMES+1)
    except (wave.Error,EOFError) as exc:
        raise ValueError(f'Cannot read microphone WAV: {exc}') from exc
    if len(pcm)%2:
        raise ValueError('Microphone returned an incomplete 16-bit sample. Release the button and record again.')
    frames=len(pcm)//2
    if frames<1600:
        raise ValueError(f'Only {frames/16000:.3f} seconds of audio received. Hold the button for at least half a second after Recording appears.')
    if frames>MAX_FRAMES:
        raise ValueError('Recording exceeds 30 seconds. Use a shorter message.')
    # SIGINT/streaming recorders may leave a larger declared data length. Preserve
    # every actual sample and regenerate only the RIFF/data length fields.
    out=io.BytesIO()
    with wave.open(out,'wb') as target:
        target.setnchannels(1);target.setsampwidth(2);target.setframerate(16000)
        target.writeframes(pcm)
    return out.getvalue()
