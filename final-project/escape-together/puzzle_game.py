"""Authoritative two-role picture/voice puzzle and physical joystick menu."""
import base64
import io
import math
import secrets
import wave
from audio_wav import normalize_wav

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
        self.auto_match_since=None
        self.auto_match_progress=0
        self.slots = [None]*3
        self.recording = 'IDLE'
        self.capture_id = None
        self.clip = None
        self.previewed = False
        self.ptt={p:{'armed':False,'pressed':False,'candidate':None,'since':0} for p in 'AB'}
        self.record_device=''
        self.record_error=''
        self.heard={p:False for p in 'AB'}
        self.play_serial=0
        self.play_events={p:None for p in 'AB'}
        self.playback={p:{'state':'IDLE','error':'','device':'','playId':None,'clipId':None} for p in 'AB'}
        self.feedback = 'Describe the pictures and which way the bird faces.'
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
            return [] # Dedicated button and webpage pointer hold control push-to-talk.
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
        elif kind in ('record','rerecord') and speaker and self.recording not in ('STARTING','RECORDING','UPLOADING'):
            self.capture_id = secrets.token_urlsafe(16)
            self.clip, self.previewed = None, False
            self.heard={p:False for p in 'AB'}
            self.play_events={p:None for p in 'AB'}
            self.recording = 'STARTING'
            self.record_error=''
            self.feedback = 'Keep holding the blue button. Speak toward your machine.'
            return {'type':'audio_record','captureId':self.capture_id,'roundId':self.round}
        elif kind == 'stop' and speaker and self.recording in ('STARTING','RECORDING'):
            self.recording = 'UPLOADING'
            self.feedback = 'Sending your message automatically…'
            return {'type':'audio_stop','captureId':self.capture_id,'roundId':self.round}
        elif kind in ('play','preview') and self.clip and (speaker or self.clip['sent']):
            current=self.playback[player]
            if current['state'] in ('STARTING','PLAYING') and current['clipId']==self.clip['id']:
                current['state']='STOPPING'
                return {'type':'audio_stop_playback','playId':current['playId'],'clipId':current['clipId'],'roundId':self.round}
            play_id=secrets.token_urlsafe(12)
            self.playback[player]={'state':'STARTING','error':'','device':'','playId':play_id,'clipId':self.clip['id']}
            self.feedback=f'Playing the message for Player {player}…'
            return {'type':'audio_play','playId':play_id,'clipId':self.clip['id'],'roundId':self.round,
                    'data':base64.b64encode(self.clip['data']).decode()}
        elif kind == 'request_more' and not speaker:
            self.feedback = 'Your partner asked for another clue. Hold the blue button and explain again.'
        else:
            raise ValueError('This action is not available for your role right now.')
        return None

    def accept_audio(self, player, packet):
        if (self.role(player) != 'speaker' or packet.get('captureId') != self.capture_id
                or packet.get('roundId') != self.round or self.recording not in ('STARTING','RECORDING','UPLOADING')):
            return False
        if packet.get('type') == 'audio_status':
            self.record_device=str(packet.get('device','USB microphone'))[:160]
            if self.recording!='UPLOADING':
                self.recording='RECORDING'
                self.feedback='Recording… keep holding. Let go to send.'
            return True
        if packet.get('type') == 'audio_error':
            self.recording = 'ERROR'
            self.record_error=str(packet.get('error','Microphone unavailable.'))[:500]
            self.feedback = self.record_error
            self.ptt[player].update(armed=False,pressed=False)
            return True
        try:
            encoded = packet.get('data')
            if not isinstance(encoded,str) or len(encoded) > 1400000:
                raise ValueError('Recording is too large.')
            data = base64.b64decode(encoded,validate=True)
            data=normalize_wav(data)
            self.clip = {'id':secrets.token_urlsafe(12),'data':data,'roundId':self.round,'speaker':player,'sent':True}
            self.recording = 'SENT'
            self.previewed = False
            self.record_device=str(packet.get('device',self.record_device))[:160]
            self.feedback = 'Message sent! Partner: press the blue button to listen.'
            return True
        except (ValueError, wave.Error, EOFError) as exc:
            self.recording = 'ERROR'
            self.record_error=f'Recording could not be sent: {exc}'[:500]
            self.feedback = self.record_error
            return False

    def accept_playback(self,player,packet):
        current=self.playback[player]
        if (not current['playId'] or packet.get('roundId')!=self.round or packet.get('playId')!=current['playId']
                or packet.get('clipId')!=current['clipId'] or packet.get('status') not in ('PLAYING','STOPPED','ENDED','ERROR')):
            return False
        current['state']=packet['status']
        if packet['status'] in ('PLAYING','ENDED'):
            self.heard[player]=True
        current['device']=str(packet.get('device',current['device']))[:180]
        current['error']=str(packet.get('error',''))[:500]
        return True

    def audio_for(self, player, clip_id):
        clip = self.clip
        if isinstance(clip_id,str) and clip_id.isascii() and clip and clip['roundId']==self.round and secrets.compare_digest(clip['id'],clip_id) and (player==clip['speaker'] or clip['sent']):
            return clip['data']
        return None

    def button_cue(self, player, game, now):
        if not self.active or self.done or self.paused(game,now):
            return 'off','Waiting for both players.'
        if self.round in self.opened:
            return 'pulse','Press the blue button when you are ready for the next round.'
        if self.role(player)=='speaker':
            if self.recording in ('STARTING','RECORDING'):
                return 'solid','Keep holding while you talk. Let go to send.'
            if self.recording=='UPLOADING':
                return 'off','Sending your message…'
            return 'pulse','Hold the blue button and describe your pictures. Let go to send.'
        output=self.playback[player]['state']
        if output in ('STARTING','PLAYING'):
            return 'pulse','Press the blue button to stop listening.'
        if self.clip and self.clip['sent'] and not self.heard[player]:
            return 'pulse','Press the blue button to hear your partner.'
        items=self.items(player)
        focus=min(self.menus[player]['focus'],max(0,len(items)-1))
        if items and items[focus]==('command','play'):
            return 'pulse','Press the blue button to listen again.'
        if items and items[focus]==('command','request_more'):
            return 'pulse','Press the blue button to ask for another clue.'
        if all(self.slots):
            return 'pulse','Let go to open the lock, or press the blue button to check.'
        return 'off','Tilt left/right to pick a dial. Up/down changes its symbol.'

    def snapshot(self, player, version, game, now):
        role = self.role(player)
        clip = self.clip if self.clip and (role=='speaker' or self.clip['sent']) else None
        shared = {'roundId':self.round,'roundToken':self.round_token,'openedLocks':len(self.opened),'lockOpened':self.round in self.opened,
                  'audioId':clip['id'] if clip else None,'audioRoundId':self.round if clip else None,
                  'recordingState':self.recording,'recordDevice':self.record_device,'recordError':self.record_error,'playing':self.playback[player]['state']=='PLAYING','canSend':self.previewed,'feedback':self.feedback}
        cue,hint=self.button_cue(player,game,now)
        private = {'buttonCue':cue,'buttonHint':hint,'role':role,'audioPlay':None,'piPlayback':dict(self.playback[player]),'focus':self.menus[player]['focus'],'holdProgress':self.menus[player]['progress'],'matchProgress':self.auto_match_progress if role=='decoder' else 0,
                   'pttAvailable':type((game.inputs[player] or {}).get('pttButton')) is bool,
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

    def ptt_actions(self,game,now):
        actions=[]
        if not self.active or self.done:
            return actions
        for player in 'AB':
            button=self.ptt[player]
            sample=game.inputs[player] or {}
            value=sample.get('pttButton')
            speaker=self.role(player)=='speaker'
            locked=self.round in self.opened
            if self.paused(game,now) or type(value) is not bool:
                if speaker and button['pressed'] and self.recording in ('STARTING','RECORDING'):
                    actions.append((player,{'type':'stop'},self.round))
                button.update(armed=False,pressed=False,candidate=None)
                continue
            if value is not button['candidate']:
                button.update(candidate=value,since=now)
            if now-button['since'] < .04:
                continue
            if not value:
                if speaker and button['pressed'] and self.recording in ('STARTING','RECORDING'):
                    actions.append((player,{'type':'stop'},self.round))
                button.update(armed=True,pressed=False)
            elif button['armed'] and not button['pressed']:
                button.update(armed=False,pressed=True)
                if locked:
                    actions.append((player,{'type':'next_round'},self.round))
                elif speaker:
                    if self.recording not in ('STARTING','RECORDING','UPLOADING'):
                        actions.append((player,{'type':'record'},self.round))
                elif self.clip and self.clip['sent'] and (not self.heard[player] or self.playback[player]['state'] in ('STARTING','PLAYING')):
                    actions.append((player,{'type':'play'},self.round))
                else:
                    items=self.items(player)
                    focus=min(self.menus[player]['focus'],max(0,len(items)-1))
                    if items and items[focus][0]=='command':
                        actions.append((player,{'type':items[focus][1]},self.round))
                    elif all(self.slots):
                        actions.append((player,{'type':'lock_submit'},self.round))
                    else:
                        self.feedback='Choose a symbol in all three dials first. Matching symbols unlock automatically.'
        return actions

    def automatic_match(self,game,now):
        if not self.active or self.done or self.round in self.opened or self.paused(game,now):
            self.auto_match_since=None;self.auto_match_progress=0
            return []
        decoder='A' if self.role('A')=='decoder' else 'B'
        data=ROUNDS[self.round]
        pictures=data['pictures'][::-1] if data['bird']=='left' else data['pictures']
        correct=self.slots==[CHART[p] for p in pictures]
        neutral=all(abs(v)<=.25 for v in game.axes(decoder))
        if not correct or not neutral:
            self.auto_match_since=None;self.auto_match_progress=0
            return []
        if self.auto_match_since is None:
            self.auto_match_since=now
        self.auto_match_progress=max(0,min(1,(now-self.auto_match_since)/.5))
        if self.auto_match_progress>=1:
            self.auto_match_since=None
            return [(decoder,{'type':'lock_submit'},self.round)]
        return []

    def joystick_actions(self, game, now):
        actions=self.ptt_actions(game,now)
        if not self.active or self.done:
            return actions
        if self.paused(game,now):
            self.auto_match_since=None;self.auto_match_progress=0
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
        if any(a.get('type') in ('lock_edit','lock_submit','next_round') for _,a,_ in actions):
            self.auto_match_since=None;self.auto_match_progress=0
        else:
            actions.extend(self.automatic_match(game,now))
        return actions
