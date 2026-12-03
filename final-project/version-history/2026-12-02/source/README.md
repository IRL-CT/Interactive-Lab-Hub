# Escape Together — real Challenge 2, version 4

Version 4 adds two scan/steer rounds, in-game recalibration that preserves progress,
and an explicit per-player manual color confirmation fallback.

Version 3 introduced separate setup / challenge / success screens. Begin calibration
once, follow the timed prompts and hold each item or joystick position while it samples.
Only server-confirmed captures receive checkmarks. During color search the map is small;
after a shared unlock it expands and shows the player's steering direction. Completion
arrives from the server and opens a dedicated congratulations screen.

**Live two-Pi connection:** see `LIVE_SETUP.md`. Keep both sensor servers running,
then run `bash start_game.sh` on Pi A and open the two printed player links.
This connects Challenge 2 only; the original mock documentation follows below.

Open `frontend/index.html?mock=1&player=A` (or `player=B`) in a browser. Select **Challenge 3 · Voice** and `DESCRIBE_AND_DECODE`, then click **Apply snapshot**. The two mock windows are independent: no recording, audio transfer or multiplayer network exists.

## Test the two rounds in one mock window

Round 1: A is decoder; B is speaker. A sees the chart and three slots, B sees three picture icons and a left-facing bird. The mock-only **Simulate partner recording** button makes a recording available to the decoder. In the speaker view, use the simulated radio actions; preview before sending. Toggle **Simulate failed send** to try failure and retry. No microphone is accessed.

Use left/right arrow keys to move focus. On a lock slot, press up/down once and release to select the next/previous symbol; first up selects circle and first down selects star. On command items, hold down for 0.8 s and release before the next input. The visual progress bar shows the hold. Mouse clicks are also available in mock mode; clicking a slot cycles upward. The symbol IDs are circle, diamond, triangle, square, star.

For the provided mock first round, decode the speaker's left-reading picture paper; submit from the focused command after all slots are filled. Wrong submissions retain the slots. To test from the speaker side, **Simulate partner opening lock** supplies the other player's mock result. After the snapshot says the lock opened, click **Confirm next round** to deliver a mock round-change snapshot. Roles swap, inputs and mock audio reset. Repeat for the second lock. The simulation button is a test shortcut, not an actual partner or network. Selecting the round dropdown directly is also available for isolated UI tests but does not imply a previous lock was completed.

To inspect the first two challenges, use the existing mock panel. The prior map playtest remains available via `?mock=1&player=A&playtest=1`. `backup/original-playable.html` is retained. Prior Phase 0/1/2 and Paper Maze Playtest folders are untouched.

## Architecture

- `level3-view.js`: role-filtered presentation, mock keyboard focus and hold feedback; no puzzle fixture or answer validation.
- `joystick-menu.js`: focus, neutral rearm, axis dead zone/threshold and 800 ms hold logic; no hardware access.
- `mock-puzzle.js`: local test rounds, role projections, mock audio, mock answer validation and round state. It is loaded only when `mock=1` and is not secure or authoritative.
- `mock-provider.js` / `app.js`: existing snapshot flow with mock-only puzzle integration. In production, the UI accepts role-projected snapshots; actions are disabled until a real connection and input integration exist.
- `index.html`: editable inline SVG picture and geometric lock assets; no real audio or camera code.
- `map-geometry.json`: unchanged canonical `paper-maze-v1` geometry. Do not use old prototype coordinates for the server.

Run `node tests/phase3.test.cjs`, `node tests/phase3-ui.test.cjs`, `node tests/playtest-ui.test.cjs`, `node tests/playtest.test.cjs`, `node tests/map.test.cjs`, `node tests/phase2.test.cjs`, `node tests/phase1.test.cjs`, `node tests/phase0.test.cjs`, and `node tests/backup.test.cjs`.

Real microphone recording, upload, playback, physical controls, server role filtering, validation, cross-window synchronization and reconnect handling remain unimplemented. Browser visual/keyboard testing remains necessary. See `FRONTEND_BACKEND_HANDOFF.md` before connecting to Sina's backend.

## Challenge 3 visual update

Speaker and decoder presentation now use layered paper clue cards, a radio panel, illustrated decoding cards and independent lock dials. The editable SVG symbols, state provider, keyboard navigation and mock recording workflow remain separate. Symbol-change, hold, incorrect-answer and unlock feedback are visual only. This copy leaves the original Phase 3A folder intact.
