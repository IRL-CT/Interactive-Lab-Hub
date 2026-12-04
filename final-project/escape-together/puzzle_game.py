"""Authoritative two-role picture/voice puzzle and physical joystick menu."""
import base64
import io
import math
import secrets
import wave

SYMBOLS = ('circle', 'diamond', 'triangle', 'square', 'star')
CHART = {'moon': 'circle', 'wave': 'diamond', 'flame': 'triangle', 'leaf': 'square', 'sun': 'star'}
ROUNDS = ({'speaker': 'B', 'pictures': ('moon', 'wave', 'flame'), 'bird': 'left'},
          {'speaker': 'A', 'pictures': ('sun', 'leaf', 'wave'), 'bird': 'right'})


class Puzzle:
    def __init__(self):
        self.active = False
        self.round = 0
        self.opened = set()
        self.viewers = {'A': 0, 'B': 0}
        self.reset_round()

    def reset_round(self):
        self.round_token=secrets.token_urlsafe(12)
        self.slots = [None]*3
        self.recording = 'IDLE'
        self.capture_id = None
        self.clip = None
        self.previewed = False
        self.play_serial=0
        self.play_events={p:None for p in 'AB'}
        self.feedback = 'Describe the pictures and bird direction. Record on the speaker’s Pi or talk directly.'
        self.menus = {p: {'focus':0, 'armed':False, 'held':None, 'since':0, 'progress':0, 'fired':False} for p in 'AB'}
        self.last_action = {p: -100 for p in 'AB'}

    @property
    def done(self):
        return len(self.opened) == 2

    def role(self, player):
        return 'speaker' if ROUNDS[self.round]['speaker'] == player else 'decoder'

    def items(self, player):
        if self.done:
            return []
        if self.round in self.opened:
            return [('command', 'next_round')]
        if self.role(player) == 'speaker':
            available = {'IDLE':['record'], 'RECORDING':['stop'], 'PREVIEW':['preview','rerecord'],
                         'SENT':['preview','rerecord'], 'ERROR':['rerecord']}[self.recording]
            if self.previewed and self.recording in ('PREVIEW','ERROR'):
                available.append('send')
            return [('command', x) for x in available]
        available = ([('command','play')] if self.clip and self.clip['sent'] else [])
        return [('slot', i) for i in range(3)] + available + [('command','request_more')] + ([('command','lock_submit')] if all(self.slots) else [])

    def paused(self, game, now):
        return not all(self.viewers[p] and game.fresh(p, now) and all(k in game.calibration[p] for k in ('neutral','right','down')) for p in 'AB')

    def perform(self, player, action, round_id):
        if not self.active or self.done or type(round_id) is not int or round_id != self.round:
            raise ValueError('This puzzle round changed. Wait for the latest screen.')
        if not isinstance(action, dict):
            raise ValueError('Invalid puzzle action.')
        kind = action.get('type')
        if self.round in self.opened:
            if kind != 'next_round' or self.round != 0:
                raise ValueError('This lock is already open.')
            self.round = 1
            self.reset_round()
            self.feedback = 'Roles swapped. Release both joysticks before continuing.'
            return None
        speaker = self.role(player) == 'speaker'
        if kind == 'lock_edit' and not speaker:
            slot = action.get('slot')
            if type(slot) is not int or not 0 <= slot < 3 or action.get('direction') not in ('up','down'):
                raise ValueError('Invalid dial action.')
            old = self.slots[slot]
            direction = 1 if action['direction'] == 'up' else -1
            self.slots[slot] = SYMBOLS[(SYMBOLS.index(old)+direction)%len(SYMBOLS)] if old else SYMBOLS[0 if direction==1 else -1]
            self.feedback = ''
        elif kind == 'lock_submit' and not speaker and all(self.slots):
            data = ROUNDS[self.round]
            pictures = data['pictures'][::-1] if data['bird']=='left' else data['pictures']
            if self.slots == [CHART[p] for p in pictures]:
                self.opened.add(self.round)
                self.feedback = 'Both locks opened! Escape complete.' if self.done else 'Lock opened! Continue to swap roles.'
            else:
                self.feedback = 'Not quite. Check the pictures and the bird direction.'
        elif kind in ('record','rerecord') and speaker and self.recording != 'RECORDING':
            self.capture_id = secrets.token_urlsafe(16)
            self.clip, self.previewed = None, False
            self.play_events={p:None for p in 'AB'}
            self.recording = 'RECORDING'
            self.feedback = 'Recording on your Pi USB microphone. Maximum 12 seconds.'
            return {'type':'audio_record','captureId':self.capture_id,'roundId':self.round}
        elif kind == 'stop' and speaker and self.recording == 'RECORDING':
            self.feedback = 'Finishing your recording…'
            return {'type':'audio_stop','captureId':self.capture_id,'roundId':self.round}
        elif kind == 'preview' and speaker and self.clip:
            self.previewed = True
            self.play_serial+=1
            self.play_events[player]={'serial':self.play_serial,'id':self.clip['id']}
            self.feedback = 'Preview your recording, then choose Send.'
        elif kind == 'send' and speaker and self.clip and self.previewed:
            self.clip = {**self.clip, 'sent':True}
            self.recording = 'SENT'
            self.feedback = 'Recording sent. Decoder: choose Play.'
        elif kind == 'play' and not speaker and self.clip and self.clip['sent']:
            self.play_serial+=1
            self.play_events[player]={'serial':self.play_serial,'id':self.clip['id']}
            self.feedback = 'Playing your partner’s recording.'
        elif kind == 'request_more' and not speaker:
            self.feedback = 'Decoder requested more information. Speaker: explain again or record a new message.'
        else:
            raise ValueError('This action is not available for your role right now.')
        return None

    def accept_audio(self, player, packet):
        if (self.role(player) != 'speaker' or packet.get('captureId') != self.capture_id
                or packet.get('roundId') != self.round or self.recording != 'RECORDING'):
            return False
        if packet.get('type') == 'audio_error':
            self.recording = 'ERROR'
            self.feedback = str(packet.get('error','Microphone unavailable.'))[:250] + ' You can still describe the clues directly.'
            return True
        try:
            encoded = packet.get('data')
            if not isinstance(encoded,str) or len(encoded) > 600000:
                raise ValueError('Recording is too large.')
            data = base64.b64decode(encoded,validate=True)
            with wave.open(io.BytesIO(data),'rb') as stream:
                if stream.getnchannels()!=1 or stream.getsampwidth()!=2 or stream.getframerate()!=16000 or not 1600 <= stream.getnframes() <= 200000:
                    raise ValueError('Expected a 0.1–12 second mono WAV recording.')
                if len(stream.readframes(stream.getnframes())) != stream.getnframes()*2:
                    raise ValueError('Incomplete recording.')
            self.clip = {'id':secrets.token_urlsafe(12),'data':data,'roundId':self.round,'speaker':player,'sent':False}
            self.recording = 'PREVIEW'
            self.previewed = False
            self.feedback = 'Recording ready. Choose Preview, then Send.'
            return True
        except (ValueError, wave.Error, EOFError):
            self.recording = 'ERROR'
            self.feedback = 'Recording was invalid. Please record again.'
            return False

    def audio_for(self, player, clip_id):
        clip = self.clip
        if isinstance(clip_id,str) and clip_id.isascii() and clip and clip['roundId']==self.round and secrets.compare_digest(clip['id'],clip_id) and (player==clip['speaker'] or clip['sent']):
            return clip['data']
        return None

    def snapshot(self, player, version, game, now):
        role = self.role(player)
        clip = self.clip if self.clip and (role=='speaker' or self.clip['sent']) else None
        shared = {'roundId':self.round,'roundToken':self.round_token,'openedLocks':len(self.opened),'lockOpened':self.round in self.opened,
                  'audioId':clip['id'] if clip else None,'audioRoundId':self.round if clip else None,
                  'recordingState':self.recording,'playing':False,'canSend':self.previewed,'feedback':self.feedback}
        private = {'role':role,'audioPlay':self.play_events[player],'focus':self.menus[player]['focus'],'holdProgress':self.menus[player]['progress'],
                   'objective':'Describe your private pictures and bird direction.' if role=='speaker' else 'Listen to your partner and enter the symbols.'}
        if role=='speaker':
            private.update(pictures=list(ROUNDS[self.round]['pictures']),birdDirection=ROUNDS[self.round]['bird'])
        else:
            private.update(chart=[{'picture':p,'symbol':s} for p,s in CHART.items()],slots=list(self.slots))
        paused = not self.active or self.paused(game,now)
        return {'stateVersion':version,'currentPlayer':player,'level':'COMPLETE' if self.done else 3,
                'phase':'COMPLETE' if self.done else 'DESCRIBE_AND_DECODE','partnerConnected':bool(self.viewers['B' if player=='A' else 'A']),
                'connection':'connected','paused':paused,'pauseReason':'Open both third-challenge pages and connect calibrated joysticks.' if paused else '',
                'publicState':{'puzzle':shared},'privateState':private}

    def joystick_actions(self, game, now):
        actions=[]
        if not self.active or self.done:
            return actions
        if self.paused(game,now):
            for menu in self.menus.values():
                menu.update(armed=False,held=None,progress=0,fired=False)
            return actions
        for player in 'AB':
            menu=self.menus[player];items=self.items(player)
            menu['focus']=min(menu['focus'],max(0,len(items)-1))
            x,y=game.axes(player)
            if abs(x)<=.25 and abs(y)<=.25:
                menu.update(armed=True,held=None,progress=0,fired=False)
                continue
            # Leaving DOWN cancels a hold, even if no neutral reading was seen.
            if menu['held'] is not None and not (y>=.6 and abs(y)>abs(x)):
                menu.update(held=None,progress=0,fired=False)
            if menu['armed'] and max(abs(x),abs(y))>=.6 and items:
                menu['armed']=False
                if abs(x)>=abs(y):
                    menu['focus']=max(0,min(len(items)-1,menu['focus']+(1 if x>0 else -1)))
                else:
                    item=items[menu['focus']]
                    if item[0]=='slot':
                        actions.append((player,{'type':'lock_edit','slot':item[1],'direction':'up' if y<0 else 'down'},self.round))
                    elif y>0:
                        menu.update(held=item[1],since=now,progress=0,fired=False)
            if menu['held'] is not None and not menu['fired']:
                menu['progress']=max(0,min(1,(now-menu['since'])/.8))
                if menu['progress']>=1:
                    menu['fired']=True
                    actions.append((player,{'type':menu['held']},self.round))
        return actions
