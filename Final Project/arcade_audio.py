"""Play announcements and basket sounds against the round clock."""

from collections import deque
import logging
from pathlib import Path
from queue import Empty
from subprocess import DEVNULL, Popen
from time import monotonic


COUNTDOWN = ((5, 'five'), (4, 'four'), (3, 'three'), (2, 'two'), (1, 'one'))
COUNTDOWN_SECONDS = COUNTDOWN[0][0]
INTRO_LEAD_SECONDS = 1.35
START_HORN_GAP = 0.55
CLIPS = ('game-starting-in', *(clip for _, clip in COUNTDOWN),
         'ten-seconds-left', 'start', 'finish', 'basket')
CLIP_DIR = Path(__file__).resolve().parent / 'web' / 'audio'
CUE_WINDOW = 0.8
BASKET_PLAYBACK_WINDOW = 0.23


def round_cues(starts_at, ends_at):
    intro_at = starts_at - COUNTDOWN_SECONDS - INTRO_LEAD_SECONDS
    cues = [(intro_at, 'game-starting-in')]
    cues.extend((starts_at - seconds, clip) for seconds, clip in COUNTDOWN)
    cues.append((starts_at, 'start'))
    after_horn = starts_at + START_HORN_GAP
    if ends_at - starts_at >= 10:
        cues.append((max(ends_at - 10, after_horn), 'ten-seconds-left'))
    cues.extend((max(ends_at - seconds, after_horn), clip) for seconds, clip in COUNTDOWN
                if ends_at - seconds >= starts_at)
    cues.append((ends_at, 'finish'))
    return cues


def browser_cue(cues, now):
    for when, clip in reversed(cues):
        if 0 <= now - when < CUE_WINDOW:
            return {'id': when, 'clip': clip}
    return None


def play_speaker_cues(player, cues, stop, baskets):
    scheduled = deque(cues)
    try:
        while not stop.is_set() and (scheduled or not baskets.empty()):
            until_cue = scheduled[0][0] - monotonic() if scheduled else float('inf')
            if until_cue <= BASKET_PLAYBACK_WINDOW:
                # Leave the output available when an announcement or buzzer is due.
                if stop.wait(max(0, until_cue)):
                    return
                when, clip = scheduled.popleft()
                if monotonic() - when >= CUE_WINDOW:
                    continue
            else:
                try:
                    baskets.get(timeout=min(0.05, until_cue - BASKET_PLAYBACK_WINDOW))
                except Empty:
                    continue
                clip = 'basket'

            path = CLIP_DIR / f'{clip}.wav'
            with Popen([player, '-q', str(path)], stdout=DEVNULL) as playback:
                while playback.poll() is None:
                    if stop.wait(0.05):
                        playback.terminate()
                        return
                if playback.returncode:
                    logging.warning('Could not play %s on the Pi speaker. Check the default audio output.', clip)
                    return
    except OSError:
        logging.exception('Could not play audio on the Pi speaker')
