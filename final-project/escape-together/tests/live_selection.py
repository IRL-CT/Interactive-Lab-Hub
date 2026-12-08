"""Real WebSocket selection/restart tests, with simulated connected controllers."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import urlsplit
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from live_game import REFS
from live_network import free_port


class SelectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_selection_restart_and_stale_commands(self):
        root = Path(__file__).resolve().parents[1]
        stopped = []
        input_path = None

        async def sensor(ws):
            role = 'A'
            async def read():
                nonlocal role
                async for raw in ws:
                    message=json.loads(raw)
                    if message.get('type')=='camera_role': role=message['role']
                    stopped.append({**message,'owner':role})
            task = asyncio.create_task(read())
            try:
                seq = 0
                while True:
                    seq += 1
                    await ws.send(json.dumps({'type':'hardware_input', 'seq':seq, 'joystickValid':True,
                        'joystick':{**json.loads(input_path.read_text()).get('_joystick',{}).get(role,{'x':500,'y':500}),'pressed':False}, 'sensorValid':True,
                        'camera':{'valid':True,'value':.65 if role=='A' else .55,'ageMs':0,'status':'Tracking'},
                        'colorRaw':json.loads(input_path.read_text())[role], 'colorAgeMs':0}))
                    await asyncio.sleep(.04)
            except (ConnectionClosed, FileNotFoundError):
                pass
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

        async def receive(ws, predicate):
            async with asyncio.timeout(6):
                while True:
                    state = json.loads(await ws.recv())
                    if predicate(state):
                        return state

        async def command(ws, data, ok=True):
            await ws.send(json.dumps(data))
            notice = await receive(ws, lambda s:s.get('type')=='notice' and not s.get('busy'))
            self.assertEqual(notice['ok'], ok, notice)
            return notice

        async with serve(sensor, '127.0.0.1', 0) as sensors:
            with tempfile.TemporaryDirectory() as directory:
                state_dir = Path(directory)
                input_path = state_dir/'sensors.json'
                input_path.write_text(json.dumps({p:{'r':80,'g':10,'b':10,'clear':100} for p in 'AB'}))
                (state_dir/'calibration.json').write_text(json.dumps({p:REFS for p in 'AB'}))
                (state_dir/'camera-calibration.json').write_text(json.dumps({p:{'closed':.1,'open':1.1} for p in 'AB'}))
                http_port, port = free_port(), free_port()
                address = f'ws://127.0.0.1:{sensors.sockets[0].getsockname()[1]}'
                proc = await asyncio.create_subprocess_exec(sys.executable, '-u', str(root/'game_server.py'),
                    '--host','127.0.0.1','--http-port',str(http_port),'--ws-port',str(port),
                    '--pi-a',address,'--pi-b',address, env={**os.environ,'ESCAPE_STATE_DIR':directory},
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
                try:
                    links = {}
                    async with asyncio.timeout(8):
                        while len(links)<2:
                            line = (await proc.stdout.readline()).decode()
                            if line.startswith('Player '): links[line[7]] = line.split(': ',1)[1].strip()
                    urls = {p:f'ws://127.0.0.1:{port}/?{urlsplit(url).query}' for p,url in links.items()}
                    if os.environ.get('ESCAPE_SELECTION_BROWSER') == '1':
                        test = await asyncio.create_subprocess_exec('node', str(root/'tests/selection-browser.cjs'), f'http://127.0.0.1:{http_port}', str(input_path), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
                        output, _ = await asyncio.wait_for(test.communicate(), 90)
                        self.assertEqual(test.returncode, 0, output.decode())
                        print(output.decode().strip())
                        return

                    async def agree(a, b, data, expected):
                        await command(a, {**data, 'sessionVersion':expected})
                        first = await receive(a, lambda s:s.get('session',{}).get('proposal'))
                        self.assertEqual(first['session']['version'], expected)
                        self.assertEqual(first['session']['proposal']['ready'], {'A':True,'B':False})
                        self.assertTrue(first['paused'])
                        # Two clicks from A are still only one ready player.
                        await command(a, {**data, 'sessionVersion':expected})
                        same = await receive(b, lambda s:(s.get('session',{}).get('proposal') or {}).get('id') == first['session']['proposal']['id'])
                        self.assertEqual(same['session']['version'], expected)
                        prop_id = same['session']['proposal']['id']
                        await command(b, {'type':'session_ready','proposalId':prop_id,'sessionVersion':expected})
                        for ws in (a,b):
                            result = await receive(ws, lambda s:s.get('session',{}).get('version')==expected+1 and not s['session']['proposal'])
                        return result

                    async with connect(urls['A']) as a, connect(urls['B']) as b:
                        await receive(a,lambda s:s.get('publicState',{}).get('hardware',{}).get('A',{}).get('online'))
                        await agree(a,b,{'type':'select_challenge','challenge':2},0)
                        fresh=await receive(a,lambda s:s.get('publicState',{}).get('started'))
                        self.assertTrue(fresh['publicState']['hardware']['A']['ready'])
                        self.assertTrue(fresh['publicState']['hardware']['B']['ready'])
                        await command(a,{'type':'start','sessionVersion':1},False)
                        await agree(a,b,{'type':'restart_challenge'},1)
                        restarted=await receive(a,lambda s:s.get('publicState',{}).get('started'))
                        self.assertEqual(restarted['publicState']['navigation']['position'],{'x':65,'y':350})
                        self.assertTrue(restarted['publicState']['hardware']['A']['ready'])
                        self.assertIn('neutral',restarted['publicState']['hardware']['A']['steps'])
                        await command(b,{'type':'restart_challenge','sessionVersion':0},False)
                        await command(a,{'type':'select_challenge','challenge':True,'sessionVersion':2},False)
                        # Cancelled proposals cannot later be confirmed by a stale click.
                        await command(a,{'type':'select_challenge','challenge':1,'sessionVersion':2})
                        waiting = await receive(a,lambda s:s.get('session',{}).get('proposal'))
                        prop_id = waiting['session']['proposal']['id']
                        await command(b,{'type':'select_challenge','challenge':3,'sessionVersion':2},False)
                        await command(b,{'type':'session_cancel','proposalId':prop_id,'sessionVersion':2})
                        await command(a,{'type':'session_ready','proposalId':prop_id,'sessionVersion':2},False)
                        await agree(a,b,{'type':'select_challenge','challenge':3},2)
                        await command(b,{'type':'start','sessionVersion':3},False)
                    async with connect(urls['A']+'&chapter=3') as a, connect(urls['B']+'&chapter=3') as b:
                        await command(a,{'type':'puzzle_enter','sessionVersion':3})
                        await command(b,{'type':'puzzle_enter','sessionVersion':3})
                        snap=await receive(a,lambda s:s.get('level')==3 and not s['paused'])
                        token=snap['publicState']['puzzle']['roundToken']
                        # The initial speaker B receives a real LED command, then a refresh
                        # even without any mode change (recover a missed/reset device light).
                        async with asyncio.timeout(5):
                            while len([m for m in stopped if m.get('type')=='button_light' and m.get('owner')=='B' and m.get('mode')=='pulse'])<2:
                                await asyncio.sleep(.05)
                        self.assertTrue(all(m.get('refresh') is True for m in stopped if m.get('type')=='button_light'))
                        await command(b,{'type':'puzzle_action','roundId':0,'roundToken':token,'sessionVersion':3,'action':{'type':'record'}})
                        snap=await agree(a,b,{'type':'restart_challenge'},3)
                        self.assertNotEqual(snap['publicState']['puzzle']['roundToken'],token)
                        self.assertEqual(snap['publicState']['puzzle']['recordingState'],'IDLE')
                        await command(a,{'type':'puzzle_action','roundId':0,'roundToken':token,'sessionVersion':4,'action':{'type':'lock_edit','slot':0,'direction':'up'}},False)
                        self.assertTrue(any(m.get('type')=='audio_stop' for m in stopped))
                        await agree(a,b,{'type':'select_challenge','challenge':1},4)
                    async with connect(urls['A']+'&camera=1') as a, connect(urls['B']+'&camera=1') as b:
                        await command(a,{'type':'face_enter','sessionVersion':5})
                        await command(b,{'type':'face_enter','sessionVersion':5})
                        snap=await agree(a,b,{'type':'restart_challenge'},5)
                        self.assertTrue(snap['cameraState']['ready'])
                        self.assertFalse(snap['cameraState']['done'])
                        await command(a,{'type':'select_challenge','challenge':1,'sessionVersion':6})
                        snap=await receive(a,lambda s:s.get('session',{}).get('version')==6)
                        self.assertIsNone(snap['session']['proposal'])
                        # A disconnect withdraws A's readiness, even if B confirms later.
                        await command(a,{'type':'restart_challenge','sessionVersion':6})
                        wait=await receive(b,lambda s:s.get('session',{}).get('proposal'))
                        prop_id=wait['session']['proposal']['id']
                        await a.close()
                        await receive(b,lambda s:(s.get('session',{}).get('proposal') or {}).get('ready',{}).get('A') is False)
                        await command(b,{'type':'session_ready','proposalId':prop_id,'sessionVersion':6})
                        unchanged=await receive(b,lambda s:(s.get('session',{}).get('proposal') or {}).get('ready',{}).get('B'))
                        self.assertEqual(unchanged['session']['version'],6)
                        async with connect(urls['A']+'&camera=1') as rejoined:
                            before=await receive(rejoined,lambda s:s.get('session',{}).get('proposal'))
                            self.assertFalse(before['session']['proposal']['ready']['A'])
                            await command(rejoined,{'type':'session_ready','proposalId':prop_id,'sessionVersion':6})
                            await receive(b,lambda s:s.get('session',{}).get('version')==7)
                            await receive(b,lambda s:s.get('cameraState',{}).get('done'))
                            fresh=await agree(rejoined,b,{'type':'new_game'},7)
                            self.assertEqual(fresh['session']['challenge'],1)
                            self.assertFalse(fresh['cameraState']['done'])
                            self.assertEqual(fresh['cameraState']['roundIndex'],0)
                            await command(rejoined,{'type':'select_challenge','challenge':2,'sessionVersion':8})
                            old=await receive(b,lambda s:(s.get('session',{}).get('proposal') or {}).get('challenge')==2)
                            old_id=old['session']['proposal']['id']
                            await command(rejoined,{'type':'new_game','sessionVersion':8})
                            replacement=await receive(b,lambda s:(s.get('session',{}).get('proposal') or {}).get('action')=='new_game')
                            self.assertNotEqual(replacement['session']['proposal']['id'],old_id)
                            self.assertEqual(replacement['session']['proposal']['challenge'],1)
                            self.assertEqual(replacement['session']['proposal']['ready'],{'A':True,'B':False})
                            await command(b,{'type':'session_ready','proposalId':old_id,'sessionVersion':8},False)
                            await command(b,{'type':'session_ready','proposalId':replacement['session']['proposal']['id'],'sessionVersion':8})
                            restarted=await receive(b,lambda s:s.get('session',{}).get('version')==9)
                            self.assertEqual(restarted['session']['challenge'],1)
                            self.assertFalse(restarted['cameraState']['done'])
                finally:
                    proc.terminate()
                    await proc.communicate()
