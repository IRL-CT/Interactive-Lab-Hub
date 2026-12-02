# Escape Together — Challenge 1 frontend/backend handoff

## Scope and authority

The browser renders the latest accepted, role-filtered snapshot. The server owns role binding, validity/freshness, matching, hold timing, completion and pause. Browser UI must not infer success from the values. The current Phase 1 provider is local mock code only; it is not a server and its independently chosen hold, phase and validity controls can intentionally create inconsistent snapshots for UI testing.

## Snapshot consumed by this prototype

Phase 0's local adapter accepts `stateVersion`, `currentPlayer` (`A`/`B`), `partnerConnected`, `level`, `phase`, `paused`, `publicState` and `privateState`. `connection`, `pauseReason`, `room` are also rendered or retained. Under `publicState.face` the view uses:

- `targetEye`, `targetMouth`, `eye`, `mouth`: numbers normalized to 0–1; A's eye and B's mouth are independent.
- `eyeValid`, `mouthValid`: booleans representing whether the server considers each input usable and fresh. Invalid values show tracking lost; the last displayed values can remain visible.
- `holdMs`, `holdTargetMs`: authoritative elapsed and target hold durations in milliseconds. `holdTargetMs` defaults to 1500 in the UI when absent; this is a provisional configuration, not a decision to complete.
- Top-level `phase`: expected first-level phases `CALIBRATE`, `MATCHING`, `COMPLETE`; the view displays success only for a level-1 `COMPLETE` snapshot. Transitions come from later snapshots.
- `partnerConnected`, `paused`, `pauseReason` and `connection`: connection/pause indicators. The UI displays server state; it does not start or stop server timers.
- `privateState.objective`: a role-specific task label. Role is assigned by the backend, not the player's URL in production.

This is the current frontend shape, not a finalized wire protocol. The existing adapter accepts strictly newer `stateVersion` for one role for its lifetime. Reconnection/session reset and ordering scope need agreement.

## Vision input (not implemented)

The specification proposes `vision_input` from browser to backend with `channel` (`eye` or `mouth`), normalized `value`, and boolean `valid`. A owns eye; B owns mouth. A suggested envelope contains `type`, `roomId`, `playerId`, `levelId`, `seq` and `payload`, with identity and room bound and verified by the server connection. Sequence numbers are scoped per sender/connection. The backend uses receipt time to enforce input freshness and pauses/resets the hold when either input is invalid, stale, out of tolerance or the game is paused.

No WebSocket client, camera frames, MediaPipe, hardware input or real calibration is included. Calibration UI only advances simulated steps in mock mode; it sends no data and does not claim real calibration.

## Confirmed vs agreement needed

Confirmed in project references: A controls eyes with finger distance; B controls mouth opening; both are needed; validity and hold/completion belong to the authoritative service; the player's raw camera feed need not be shared. The references propose `CALIBRATE → MATCHING → COMPLETE`, the above fields, a 1.5 s hold, 0.1 tolerance and 500 ms freshness timeout, but list thresholds as initial settings.

Agree with Sina on exact envelope and snapshot names/nesting, transport lifecycle and role binding, state-version scope on reconnect, input cadence, freshness and hold thresholds, loss/recovery/pause semantics, calibration readiness and how it is reported, target and matching indicators, room credentials, and validation/rejection behavior. The example in the Phase 0 README and the mock shapes are not a negotiated protocol.

## Challenge 2 — color tasks and navigation

Confirmed gameplay: each gate has independent A/B color tasks, 0/50/100% feedback, both scans are required to reveal the next segment, A controls horizontal and B vertical motion, and a failure returns to the last reached checkpoint without losing completed tasks or revealed roads. Revealing a segment and reaching a checkpoint are distinct events. The prototype's gates use A/B colors red/blue, yellow/red, blue/yellow for gates 0/1/2. The authoritative server validates scans, color stability, movement, collision, checkpoint events, unlocks and phase progression.

Provisional view model under `publicState.navigation`:

```js
{
  phase: 'COLOR_TASK', // COLOR_TASK | REVEAL | NAVIGATE | COMPLETE
  gateIndex: 0, targets: {A:'red', B:'blue'},
  gateCompleted: {A:false, B:false},
  clearedSegments: [], // zero-based IDs: 0 start→CP1, 1 CP1→CP2, 2 CP2→exit
  lastReachedCheckpoint: 0, // 0 = start, 1 or 2 = checkpoint
  position: {x:65, y:350}  // paper-maze-v1 start, 800×450 logical coordinates
}
```

The UI calculates the **display percentage only** from the two completion booleans and displays their individual status; it does not evaluate or lock scans. `clearedSegments` alone controls fog visibility, independent of `gateIndex`, progress and checkpoint. Thus a malformed or contradictory snapshot can show 50% with an already-cleared segment: the server must ensure only legitimate, persistent unlocks appear in that array. Previously cleared IDs should remain in every relevant snapshot. The first received snapshot is applied without an animation; only a newly appearing segment ID animates once, and repeated identical snapshots do not replay it. Reduced-motion settings disable the animation. `lastReachedCheckpoint` alone controls checkpoint indication. If targets are meant to be private in the eventual protocol, agree on a role-appropriate projection before connecting; the current test UI expects both color names for the requested two cards.

The specification suggests Pi→server `hardware_input` (`x`, `y`, `colorRaw`, `sensorValid`) and server→browser role-filtered `state_snapshot`; these are suggestions, not implemented endpoints. Discuss transport/envelope, role authorization, field names and phase ownership, gate/segment IDs, initial snapshots, sequence/version scope and reset/reconnect, freshness, pause/disconnect semantics, scan confirmation/locking, checkpoint and failure indicators, coordinates, neutral-to-resume and reveal animation coordination with Sina. Current status messages are driven by the received phase; the client neither computes movement nor transitions phases.

Mock controls deliberately make gate, A/B completion, each cleared ID, last checkpoint, and position independent. The position slider interpolates the canonical paper-maze-v1 centerline only to generate illustrative snapshots; it is not collision physics. Two mock windows remain separate and are not synchronized.

## Advanced paper maze — geometry handoff (replaces Phase 2 map coordinates)

`map-geometry.json` at the project root is the sole editable geometry definition. It defines 800×450 logical units, width 80, player radius 12, segment IDs and cubic Bézier controls. **This geometry replaces the old (75,370)/(210,370)/(555,170) route**; the server must not validate against the old prototype coordinates. Do not integrate collision until frontend and backend agree on this map version and its geometry.

| Boundary | Coordinate |
| --- | --- |
| Start | (65, 350) |
| Checkpoint 1 / segment 0→1 | (275, 155) |
| Checkpoint 2 / segment 1→2 | (550, 165) |
| Exit | (735, 315) |

Each segment contains a start `[x,y]` and cubic entries `c1`, `c2`, `end`; the next cubic starts at the previous end. Evaluate `B(t) = (1-t)^3 P0 + 3(1-t)^2 t P1 + 3(1-t)t^2 P2 + t^3 P3` for `0 ≤ t ≤ 1`. For a polyline approximation, sample each cubic in order, preserve endpoints and omit a repeated point at joins. `frontend/geometry-utils.js` samples 40 evenly spaced steps per cubic for the **mock position slider only**. Sina should select and validate the collision sampling resolution or an exact-curve method with the same data and playable tolerance; no server collision is implemented here. The nominal center clearance from a road edge is `pathWidth / 2 - playerRadius = 28`, subject to agreement on corner joins, checkpoint safe zones and numerical tolerances.

After editing the JSON run `node tools/build-map.cjs`; it regenerates inline SVG geometry in `frontend/index.html`, standalone `frontend/map.svg`, and `frontend/map-data.js`. Road and fog path `d` values come from those same curves. The editable `decorative-landscape` SVG group does not affect gameplay. Fog masks are clipped at checkpoint X coordinates to keep a locked next segment from covering the already-unlocked segment near a checkpoint; this implementation assumes the route remains X-monotone and the boundaries remain ordered. Update the clip strategy and its tests if a later map loops backward.

The centerline sampler moves a mock marker for visualization; it cannot validate free two-axis steering, collision behavior, shortcut prevention at every physical tolerance, or difficulty. Two-player testing against the authoritative backend is still needed. The regression test checks that samples are connected, within canvas bounds and that centerline pairs separated by more than 180 units of route length stay farther apart than the 80-unit road width; this sampled check is not a mathematical proof for every tolerance.

## Local paper-maze playtest

This build adds `?mock=1&playtest=1` as a development-only keyboard simulator; normal mock mode and production snapshot rendering do not activate it. Two local axes are held A/D and W/S, combined speed is limited to 140 units/s, and frame delta is capped at 50 ms. The local simulator samples every canonical cubic at 100 equal parameter steps and approximates center-to-road distance against those sampled straight segments; the provisional clearance is `80/2 - 12 = 28` logical units. User-selected unlocked segment IDs bound movement. The local version detects checkpoints sequentially, blocks a locked route, returns to the last checkpoint after leaving the road, waits for every movement key to be released, and accepts a 0.5 s neutral exit hold after both checkpoints. These are **mock-only** rules, not a server implementation or agreed final collision specification.

The authoritative backend must use the current `map-geometry.json` (`paper-maze-v1`), not the historical 75/210/555 coordinates in the older illustrative snapshot. Discuss sample resolution/error bounds, centerline distance versus safe-area unions, collision step integration, segment gating, failure and neutral-to-resume, exit hold, and reconnection with Sina before integration. Opaque path-colored backing, translucent paper-cloud fog and marker hiding are rendering-only; `clearedSegments` is the sole source of reveal state and checkpoint activation still arrives separately.

## Challenge 3 — Phase 3A frontend proposal

The server must authenticate a fixed player identity and project different private state to each client. Speaker sees `privateState.role='speaker'`, `pictures` (three stable IDs) and `birdDirection`; decoder sees `role='decoder'`, a role-appropriate `chart` and three `slots`, never the picture sequence, direction or expected answer. The speaker must not receive the decoder chart. Role filtering at the server is the security boundary; hiding HTML or distributing mock fixture code is not security. The production page does not load `mock-puzzle.js`; development fixtures are public test data only.

The present **provisional UI snapshot** reads `publicState.puzzle`: `roundId`, `openedLocks`, `lockOpened`, `audioId`, `audioRoundId`, `recordingState`, `playing`, `canSend`, `feedback`. Exact ownership/nesting needs agreement: recording/preview/playback can be local browser state while delivered audio and lock status require authoritative server confirmation. UI rejects an audio ID when its `audioRoundId` differs from current `roundId`. New rounds clear mock slots, audio, playback, recording and focus; real integration must cancel any media operations and reject late messages.

The frontend's action interface uses semantic names `record`, `stop`, `preview`, `rerecord`, `send`, `play`, `request_more`, `lock_edit`, `lock_submit`. `record`, `stop`, preview and local playback are browser operations; upload and successful audio publication need server confirmation. `lock_edit`, `lock_submit`, `request_more` and role/round changes require server validation. The development actions `simulate_partner_open` and `next_round` are mock shortcuts and are not proposed protocol events. Do not automatically advance on a local submission: only a server snapshot confirming lock-open and round transition may advance production.

The proposed wire envelope in the existing specification includes room, player, level, round and sender-scoped sequence information. Agree actual message fields, role authentication, snapshot projection, server audio IDs and round-staleness, storage/upload MIME and failures, neutral/rearm and command acknowledgement with Sina. Mock send fails/retries and all audio states are simulated; no microphone, upload, server or audible playback is implemented.

The existing canonical geometry remains `map-geometry.json` version `paper-maze-v1`: start (65,350), CP1 (275,155), CP2 (550,165), exit (735,315); the historical route is not the current integration contract.
