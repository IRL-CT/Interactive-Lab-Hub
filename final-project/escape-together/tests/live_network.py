import asyncio
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import unittest
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from live_puzzle import audio_packet
from puzzle_game import ROUNDS, CHART, SYMBOLS


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class NetworkTests(unittest.IsolatedAsyncioTestCase):
    async def test_two_sensors_two_roles_calibration_unlock_and_disconnect(self):
        root = Path(__file__).resolve().parents[1]
        self.playbacks=[]
        self.frames = {p: {"joystick": {"x": 500, "y": 500, "pressed": False},
                            "colorRaw": {"r": 50, "g": 50, "b": 50, "clear": 150}}
                       for p in "AB"}

        async def fake_sensor(ws, player):
            pending=None
            async def commands():
                nonlocal pending
                async for message in ws:
                    msg=json.loads(message)
                    if msg.get('type')=='audio_record':
                        pending=msg
                        await ws.send(json.dumps({'type':'audio_status','captureId':msg['captureId'],'roundId':msg['roundId'],'device':'USB PnP'}))
                    elif msg.get('type')=='audio_play':
                        self.playbacks.append((player,msg))
                        await ws.send(json.dumps({'type':'audio_play_status','playId':msg['playId'],'clipId':msg['clipId'],'roundId':msg['roundId'],'status':'PLAYING','device':'UACDemoV10'}))
                    elif msg.get('type')=='audio_stop' and pending and msg.get('captureId')==pending['captureId']:
                        await ws.send(json.dumps(audio_packet(msg['captureId'],msg['roundId'])))
                        pending=None
            receiver=asyncio.create_task(commands())
            seq = 0
            try:
                while True:
                    seq += 1
                    await ws.send(json.dumps({"type": "hardware_input", "seq": seq,
                                             "joystickValid": True, "sensorValid": True,
                                             "colorAgeMs": 0, **self.frames[player]}))
                    await asyncio.sleep(.05)
            except ConnectionClosed:
                pass
            finally:
                receiver.cancel()
                await asyncio.gather(receiver,return_exceptions=True)

        async def receive(ws, predicate):
            async with asyncio.timeout(5):
                while True:
                    msg = json.loads(await ws.recv())
                    if predicate(msg):
                        return msg

        async def command(ws, data):
            await ws.send(json.dumps(data))
            return await receive(ws, lambda m: m.get("type") == "notice" and not m.get("busy"))

        async with serve(lambda ws: fake_sensor(ws, "A"), "127.0.0.1", 0) as sensor_a, \
                serve(lambda ws: fake_sensor(ws, "B"), "127.0.0.1", 0) as sensor_b:
            with tempfile.TemporaryDirectory() as directory:
                tmp = Path(directory)
                shutil.copy(root / "game_server.py", tmp)
                shutil.copy(root / "face_challenge.py", tmp)
                shutil.copy(root / "puzzle_game.py", tmp)
                shutil.copy(root / "audio_wav.py", tmp)
                shutil.copy(root / "map-geometry.json", tmp)
                shutil.copytree(root / "frontend", tmp / "frontend")
                http_port, ws_port = free_port(), free_port()
                proc = await asyncio.create_subprocess_exec(
                    sys.executable, "-u", str(tmp / "game_server.py"), "--host", "127.0.0.1",
                    "--http-port", str(http_port), "--ws-port", str(ws_port),
                    "--pi-a", f"ws://127.0.0.1:{sensor_a.sockets[0].getsockname()[1]}",
                    "--pi-b", f"ws://127.0.0.1:{sensor_b.sockets[0].getsockname()[1]}",
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
                try:
                    links = {}
                    async with asyncio.timeout(5):
                        while len(links) < 2:
                            line = (await proc.stdout.readline()).decode()
                            if not line:
                                self.fail("Game server exited during startup")
                            if line.startswith("Player "):
                                links[line[7]] = line.split(": ", 1)[1].strip()
                    # Local HTTP and the real WebSocket server are exercised together.
                    def fetch_page(path="/"):
                        with urlopen(f"http://127.0.0.1:{http_port}{path}", timeout=3) as response:
                            return response.read().decode()
                    self.assertIn('href="/join/A?choose=1"', await asyncio.to_thread(fetch_page))
                    self.assertIn('src="live-connection.js?v=4"', await asyncio.to_thread(fetch_page, "/?mock=1"))

                    def api(path, method="GET"):
                        try:
                            with urlopen(Request(f"http://127.0.0.1:{http_port}{path}", method=method), timeout=3) as response:
                                return response.status, json.load(response)
                        except HTTPError as exc:
                            return exc.code, json.load(exc)

                    self.assertTrue((await asyncio.to_thread(api, "/healthz"))[1]["safeToUpdate"])
                    self.assertEqual((await asyncio.to_thread(api, "/api/maintenance/begin", "POST"))[0], 200)
                    self.assertTrue((await asyncio.to_thread(api, "/healthz"))[1]["updating"])
                    await asyncio.to_thread(api, "/api/maintenance/end", "POST")
                    def join():
                        with urlopen(f"http://127.0.0.1:{http_port}/join/A", timeout=3) as response:
                            return response.geturl()
                    joined = await asyncio.to_thread(join)
                    self.assertEqual(urlsplit(joined).query, urlsplit(links["A"]).query)
                    self.assertEqual(json.loads((tmp / "player-links.json").read_text())["A"], urlsplit(joined).query.split("token=")[1].split("&")[0])
                    if os.environ.get("ESCAPE_BROWSER_TEST") == "1":
                        browser = await asyncio.create_subprocess_exec(
                            "node", str(root / "tests/live-browser.cjs"), links["A"], links["B"],
                            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
                        output, _ = await asyncio.wait_for(browser.communicate(), 45)
                        self.assertEqual(browser.returncode, 0, output.decode())
                    async with connect(f"ws://127.0.0.1:{ws_port}/?token=invalid") as invalid:
                        with self.assertRaises(ConnectionClosed):
                            await invalid.recv()
                    async with connect(f"ws://127.0.0.1:{ws_port}/?{urlsplit(links['A']).query}&camera=1") as a, \
                            connect(f"ws://127.0.0.1:{ws_port}/?{urlsplit(links['B']).query}&camera=1") as b:
                        await receive(a, lambda m: m.get("publicState", {}).get("hardware", {}).get("B", {}).get("online"))
                        # Horizontal reversal is role-scoped and persisted separately.
                        self.assertTrue((await command(a, {'type':'set_horizontal_inverted','enabled':True}))['ok'])
                        setting_state=await receive(a,lambda m:m.get('publicState',{}).get('hardware',{}).get('A',{}).get('invertHorizontal') is True)
                        self.assertTrue(json.loads((tmp/'controller-settings.json').read_text())['invertHorizontalA'])
                        self.assertTrue((await command(b, {'type':'set_horizontal_inverted','enabled':False}))['ok'])
                        self.assertFalse(json.loads((tmp/'controller-settings.json').read_text())['invertHorizontalB'])
                        self.assertTrue((await command(b, {'type':'set_horizontal_inverted','enabled':True}))['ok'])
                        self.assertTrue((await command(a, {'type':'set_horizontal_inverted','enabled':False}))['ok'])
                        # Exercise real camera transport with simulated inference values.
                        self.assertTrue((await command(a, {"type":"face_enter"}))["ok"])
                        self.assertTrue((await command(b, {"type":"face_enter"}))["ok"])
                        for step in ('closed', 'open'):
                            for p in 'AB':
                                value = (.1 if p=='A' else .02) if step=='closed' else (1.1 if p=='A' else .42)
                                self.frames[p]['camera'] = {'valid':True,'value':value,'ageMs':0,'status':'Tracking', 'preview':'YWJj' if p=='A' else 'ZGVm'}
                            await asyncio.sleep(.75)
                            for ws in (a,b):
                                self.assertTrue((await command(ws, {'type':'face_capture','step':step}))["ok"])
                        self.assertTrue((tmp/'camera-calibration.json').exists())
                        for index,targets in enumerate(((.55,.45),(.8,.7),(.25,.8))):
                            self.frames['A']['camera']['value']=.1+targets[0]
                            self.frames['B']['camera']['value']=.02+targets[1]*.4
                            matched=await receive(a,lambda m:m.get('cameraState',{}).get('roundIndex')==index and m['cameraState'].get('roundDone'))
                            self.assertEqual(matched['cameraState']['preview'],'YWJj')
                            self.assertNotIn('ZGVm',json.dumps(matched))
                            self.assertEqual(matched['cameraState']['done'],index==2)
                            await receive(b,lambda m:m.get('cameraState',{}).get('roundIndex')==index and m['cameraState'].get('roundDone'))
                            if index<2:
                                self.assertIn('Waiting',(await command(a,{'type':'face_next','roundIndex':index}))['message'])
                                waiting=await receive(b,lambda m:m.get('session',{}).get('proposal'))
                                self.assertEqual(waiting['cameraState']['roundIndex'],index)
                                self.assertTrue((await command(b,{'type':'session_ready','proposalId':waiting['session']['proposal']['id']}))['ok'])
                                await receive(a,lambda m:m.get('cameraState',{}).get('roundIndex')==index+1)
                                self.assertFalse((await command(a,{'type':'face_next','roundIndex':index}))['ok'])
                        for ws in (a,b):
                            self.assertTrue((await command(ws, {'type':'select_challenge','challenge':2}))['ok'])
                    async with connect(f"ws://127.0.0.1:{ws_port}/?{urlsplit(links['A']).query}") as a, \
                            connect(f"ws://127.0.0.1:{ws_port}/?{urlsplit(links['B']).query}") as b:
                        for step in ("neutral", "right", "down", "empty", "red", "yellow", "blue"):
                            for p in "AB":
                                self.frames[p]["joystick"] = {"x": 900 if step == "right" else 500,
                                                               "y": 100 if step == "down" else 500,
                                                               "pressed": False}
                                rgb = {"red": (80, 10, 10), "yellow": (48, 48, 4),
                                       "blue": (10, 10, 80)}.get(step, (50, 50, 50))
                                self.frames[p]["colorRaw"] = dict(zip(("r", "g", "b", "clear"), (*rgb, sum(rgb))))
                            for ws in (a, b):
                                notice = await command(ws, {"type": "calibrate", "step": step})
                                self.assertIn(f"Saved {step}", notice["message"])
                        for step,clear in [('bright',100),('dark',0)]:
                            self.frames['B']['colorRaw']={'r':clear,'g':0,'b':0,'clear':clear}
                            self.assertTrue((await command(b, {'type':'calibrate','step':step}))['ok'])
                        saved = json.loads((tmp / "calibration.json").read_text())
                        self.assertIn("blue", saved["A"])
                        self.assertIn("neutral", saved["B"])
                        notice = await command(a, {"type": "reset_calibration", "scope": "colors"})
                        self.assertTrue(notice["ok"])
                        saved = json.loads((tmp / "calibration.json").read_text())
                        self.assertNotIn("red", saved["A"])
                        self.assertIn("right", saved["A"])
                        self.assertIn("red", saved["B"])
                        for step in ("empty", "red", "yellow", "blue"):
                            rgb = {"red": (80, 10, 10), "yellow": (48, 48, 4),
                                   "blue": (10, 10, 80)}.get(step, (50, 50, 50))
                            self.frames["A"]["colorRaw"] = dict(zip(("r", "g", "b", "clear"), (*rgb, sum(rgb))))
                            self.assertIn("Saved", (await command(a, {"type": "calibrate", "step": step}))["message"])
                        self.assertIn('Waiting', (await command(a, {'type':'start'}))['message'])
                        self.assertIn('Challenge started', (await command(b, {'type':'start'}))['message'])
                        self.assertEqual((await asyncio.to_thread(api, "/api/maintenance/begin", "POST"))[0], 409)
                        self.frames["A"]["colorRaw"] = {"r": 80, "g": 10, "b": 10, "clear": 100}
                        self.frames["B"]["colorRaw"] = {"r": 33, "g": 33, "b": 34, "clear": 100}
                        state = await receive(a, lambda m: m.get("publicState", {}).get("navigation", {}).get("clearedSegments") == [0])
                        self.assertEqual(state["currentPlayer"], "A")
                        saved_position = state["publicState"]["navigation"]["position"]
                        notice = await command(a, {"type": "reset_calibration", "scope": "colors"})
                        self.assertTrue(notice["ok"])
                        paused_setup = await receive(a, lambda m: m.get("publicState", {}).get("hardware", {}).get("A", {}).get("recalibrating"))
                        self.assertTrue(paused_setup["paused"])
                        self.assertTrue(paused_setup["publicState"]["started"])
                        self.assertEqual(paused_setup["publicState"]["navigation"]["position"], saved_position)
                        self.assertEqual(paused_setup["publicState"]["navigation"]["clearedSegments"], [0])
                        self.assertTrue((await command(a, {"type": "cancel_calibration"}))["ok"])
                        resumed = await receive(a, lambda m: "publicState" in m and not m["publicState"]["hardware"]["A"]["recalibrating"])
                        self.assertEqual(resumed["publicState"]["navigation"]["clearedSegments"], [0])
                        await b.close()
                        paused = await receive(a, lambda m: m.get("paused") and not m.get("partnerConnected", True))
                        self.assertEqual(paused["publicState"]["navigation"]["clearedSegments"], [0])
                        self.assertIn('Waiting', (await command(a, {'type':'restart'}))['message'])
                        wait_state = await receive(a, lambda m:m.get('session',{}).get('proposal'))
                        self.assertTrue((await command(a, {'type':'session_cancel','proposalId':wait_state['session']['proposal']['id']}))['ok'])
                        await a.close()
                    # Real third-challenge sockets and audio download, using simulated Pi recording.
                    async with connect(f"ws://127.0.0.1:{ws_port}/?{urlsplit(links['A']).query}&chapter=3") as a, \
                            connect(f"ws://127.0.0.1:{ws_port}/?{urlsplit(links['B']).query}&chapter=3") as b:
                        for ws in (a,b):
                            self.assertTrue((await command(ws, {'type':'select_challenge','challenge':3}))['ok'])
                        self.assertTrue((await command(a,{'type':'puzzle_enter'}))['ok'])
                        self.assertTrue((await command(b,{'type':'puzzle_enter'}))['ok'])
                        state=await receive(a,lambda m:m.get('level')==3 and not m.get('paused'))
                        current_token=state['publicState']['puzzle']['roundToken']
                        async def action(ws,kind,**fields):
                            return await command(ws,{'type':'puzzle_action','roundId':0,'roundToken':current_token,'action':{'type':kind,**fields}})
                        self.assertFalse((await action(a,'record'))['ok'])
                        self.assertTrue((await action(b,'record'))['ok'])
                        self.assertTrue((await action(b,'stop'))['ok'])
                        speaker_state=await receive(b,lambda m:m.get('publicState',{}).get('puzzle',{}).get('recordingState')=='SENT')
                        clip_id=speaker_state['publicState']['puzzle']['audioId']
                        token_a=urlsplit(links['A']).query.split('token=')[1].split('&')[0]
                        token_b=urlsplit(links['B']).query.split('token=')[1].split('&')[0]
                        def audio_status(token):
                            try:
                                with urlopen(f'http://127.0.0.1:{http_port}/audio.wav?token={token}&id={clip_id}',timeout=3) as response:
                                    return response.status,response.read()
                            except HTTPError as exc:return exc.code,b''
                        self.assertEqual((await asyncio.to_thread(audio_status,'invalid-token'))[0],404)
                        self.assertEqual((await asyncio.to_thread(audio_status,token_b))[1][:4],b'RIFF')
                        self.assertEqual((await asyncio.to_thread(audio_status,token_a))[1][:4],b'RIFF')
                        self.assertTrue((await action(a,'play'))['ok'])
                        played=await receive(a,lambda m:m.get('privateState',{}).get('piPlayback',{}).get('state')=='PLAYING')
                        self.assertEqual(played['privateState']['piPlayback']['device'],'UACDemoV10')
                        self.assertEqual(self.playbacks[0][0],'A')
                        self.assertEqual(self.playbacks[0][1]['clipId'],clip_id)
                        self.assertNotIn('volume', self.playbacks[0][1])
                        self.assertTrue((await action(b,'preview'))['ok'])
                        await receive(b,lambda m:m.get('privateState',{}).get('piPlayback',{}).get('state')=='PLAYING')
                        self.assertEqual(next(packet for owner,packet in self.playbacks if owner=='B')['volume'],100)
                        data=ROUNDS[0];pics=data['pictures'][::-1]
                        for i,picture in enumerate(pics):
                            for n in range(SYMBOLS.index(CHART[picture])+1):self.assertTrue((await action(a,'lock_edit',slot=i,direction='up'))['ok'])
                        self.assertTrue((await action(a,'lock_submit'))['ok'])
                        self.assertIn('Waiting', (await action(a,'next_round'))['message'])
                        waiting_round = await receive(a, lambda m:m.get('session',{}).get('proposal'))
                        self.assertEqual(waiting_round['publicState']['puzzle']['roundId'], 0)
                        self.assertTrue((await action(b,'next_round'))['ok'])
                        swapped=await receive(a,lambda m:m.get('publicState',{}).get('puzzle',{}).get('roundId')==1)
                        self.assertEqual(swapped['privateState']['role'],'speaker')
                        self.assertNotIn('chart',swapped['privateState'])
                        self.assertEqual((await asyncio.to_thread(audio_status,token_a))[0],404)
                        self.assertFalse((await action(a,'record'))['ok']) # old round/token
                        self.assertEqual((await asyncio.to_thread(api,'/api/maintenance/begin','POST'))[0],409)
                finally:
                    if proc.returncode is None:
                        proc.terminate()
                    logs, _ = await asyncio.wait_for(proc.communicate(), 5)
                    if logs and b"retrying" in logs:
                        print(logs.decode())


if __name__ == "__main__":
    unittest.main()
