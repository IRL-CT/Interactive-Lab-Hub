"""Server-authoritative shared camera challenge, independent of color calibration."""
from collections import deque
import json
import math
import statistics


FACE_ROUNDS = (
    {'name':'The sleepy face', 'mode':'eyes-mouth', 'hand':'eye openness', 'mouth':'mouth opening', 'A':.55, 'B':.45},
    {'name':'The surprised face', 'mode':'brows-width', 'hand':'eyebrow height', 'mouth':'mouth width', 'A':.8, 'B':.7},
    {'name':'The cheeky face', 'mode':'tilt-smile', 'hand':'head tilt', 'mouth':'smile curve', 'A':.25, 'B':.8},
)


class FaceChallenge:
    def __init__(self, calibration=None):
        self.calibration = calibration or {'A': {}, 'B': {}}
        self.inputs = {'A': None, 'B': None}
        self.history = {p: deque(maxlen=30) for p in 'AB'}
        self.active = False
        self.done = False
        self.hold = 0.0
        self.round_index = 0
        self.round_done = False
        self.targets = {p:FACE_ROUNDS[0][p] for p in 'AB'}

    def ingest(self, player, data, now):
        if not isinstance(data, dict):
            return
        value, age = data.get('value'), data.get('ageMs')
        valid = (data.get('valid') is True and type(value) in (float, int)
                 and math.isfinite(value) and 0 <= value <= 5
                 and type(age) in (float, int) and math.isfinite(age) and 0 <= age < 1000)
        status = data.get('status')
        sample = {'value': value if valid else None, 'time': now-age/1000 if valid else now-10,
                  'status': status[:240] if isinstance(status, str) else 'Waiting for camera.',
                  'preview': None}
        preview = data.get('preview')
        if isinstance(preview, str) and len(preview) < 60000 and all(c.isalnum() or c in '+/=' for c in preview):
            sample['preview'] = preview
        self.inputs[player] = sample
        if valid:
            self.history[player].append(sample)

    def fresh(self, player, now):
        sample = self.inputs[player]
        return bool(sample and sample['value'] is not None and now-sample['time'] < 0.8)

    def capture(self, player, step, now):
        if step not in ('closed', 'open'):
            raise ValueError('Choose closed or open.')
        if self.done or self.round_done:
            raise ValueError('Restart the camera challenge before recalibrating.')
        samples = [s['value'] for s in self.history[player] if now-s['time'] < 0.65]
        if not self.fresh(player, now) or len(samples) < 3:
            raise ValueError('Tracking not stable yet. Hold your hand/face still for a second, then retry.')
        if max(samples)-min(samples) > (0.35 if player == 'A' else 0.18):
            raise ValueError('Keep this pose steady for a second, then capture again.')
        value = statistics.median(samples)
        cfg = self.calibration[player]
        if step == 'open' and ('closed' not in cfg or value-cfg['closed'] < (0.12 if player == 'A' else 0.06)):
            raise ValueError('Capture closed first, then open wider and retry.')
        if step == 'closed':
            cfg.pop('open', None)
        cfg[step] = value
        self.hold = 0

    def ready(self, player):
        cfg = self.calibration[player]
        return all(type(cfg.get(k)) in (int, float) and math.isfinite(cfg[k]) for k in ('closed', 'open')) and cfg['open'] > cfg['closed']

    def value(self, player, now):
        if not self.ready(player) or not self.fresh(player, now):
            return 0.0
        cfg = self.calibration[player]
        return max(0, min(1, (self.inputs[player]['value']-cfg['closed'])/(cfg['open']-cfg['closed'])))

    def tick(self, dt, now, views):
        if not self.active or self.done or self.round_done:
            return
        good = all(views[p] and self.ready(p) and self.fresh(p, now)
                   and abs(self.value(p, now)-self.targets[p]) <= 0.18 for p in 'AB')
        self.hold = min(1.2, self.hold+min(0.05, max(0, dt))) if good else 0
        if self.hold >= 1.2-1e-8:
            self.round_done, self.active = True, False
            self.done = self.round_index == len(FACE_ROUNDS)-1

    def snapshot(self, player, now, views):
        own = self.inputs[player] or {}
        info = FACE_ROUNDS[self.round_index]
        return {'active': self.active, 'done': self.done,
                'roundIndex':self.round_index, 'roundCount':len(FACE_ROUNDS),
                'roundDone':self.round_done, 'roundName':info['name'],
                'handControl':info['hand'], 'mouthControl':info['mouth'],
                'steps': list(self.calibration[player]), 'ready': self.ready(player),
                'partnerReady': self.ready('B' if player == 'A' else 'A'),
                'status': own.get('status', 'Waiting for USB camera.'),
                'tracking': self.fresh(player, now), 'preview': own.get('preview'),
                'face': {'mode':info['mode'], 'roundIndex':self.round_index, 'roundCount':len(FACE_ROUNDS), 'roundName':info['name'], 'handControl':info['hand'], 'mouthControl':info['mouth'], 'eye': self.value('A', now), 'mouth': self.value('B', now),
                         'targetEye': self.targets['A'], 'targetMouth': self.targets['B'],
                         'eyeValid': bool(views['A'] and self.fresh('A', now)),
                         'mouthValid': bool(views['B'] and self.fresh('B', now)),
                         'holdMs': self.hold*1000, 'holdTargetMs': 1200}}

    def next_round(self, expected_round):
        if type(expected_round) is not int or expected_round != self.round_index or not self.round_done or self.done:
            raise ValueError('Match this face first and wait for both players to be ready.')
        self.round_index += 1
        self.targets = {p:FACE_ROUNDS[self.round_index][p] for p in 'AB'}
        self.round_done, self.hold, self.active = False, 0, True

    def reset(self):
        self.round_index, self.round_done = 0, False
        self.targets = {p:FACE_ROUNDS[0][p] for p in 'AB'}
        self.done, self.active, self.hold = False, True, 0
