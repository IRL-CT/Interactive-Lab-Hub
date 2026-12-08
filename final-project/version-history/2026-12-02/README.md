# December 2, 2026: v1-v4 history

This directory restores the source from four original ZIPs as four successive Git commits. The archive commits were created during later organization. The date refers to the original builds, not a claim that those Git commits existed during development.

| Version | Main changes | Commit |
| --- | --- | --- |
| v1 | First live Game 2: two-Pi sensor input, shared game state, joystick/color calibration and cooperative navigation. | [6782fa3](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/6782fa3c406e988e16e9df84e21e3f5f03f749ef) |
| v2 | Shorter sampling delay, per-player calibration reset, raw joystick display, rotated-axis detection and input feedback. | [3e3fd13](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/3e3fd13b507d339b39b388e31f640138c3ea34af) |
| v3 | Guided automatic sampling, separate setup/game/success screens and server-confirmed progress. | [fa703f4](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/fa703f4fa0895069167c31dc1b90896a3290b30d) |
| v4 | Two color rounds, in-game recalibration preserving progress, resume/cancel and explicit per-player manual confirmation. | [a961c26](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/a961c26c9969b8616a6cd42fcdad9a8685bcc776) |

## Inspecting and retrieving versions

- `source/` contains the original v4 source. Open a commit above and select Browse files to inspect that version's `final-project/version-history/2026-12-02/source/`.
- Compare neighboring commits to inspect changes. Restore historical files into a separate directory and follow that snapshot's LIVE_SETUP.md.
- `manifests/v1.json` through `v4.json` record original ZIP names, ZIP SHA-256 hashes and hashes of each extracted file.
- Runtime calibration and recordings are excluded. Files absent from an original ZIP were not invented or added to its snapshot.

## Deployed code

The deployed implementation remains in [escape-together](../../escape-together/), including later startup, Git update and sensor-service work. The historical archive did not replace it with old code. Use the [final archive](../../ARCHIVE.md) for current instructions.

The four ZIPs primarily implemented live Game 2. Their other game screens and mock logic did not establish real three-game hardware integration or Pi-to-Pi voice communication at that time.

## Validation during archival

- All four versions' Python source passed syntax checks.
- Each version ran `python3 -m unittest discover -s tests -p 'live*.py' -v`.
- Each ran all `tests/*.test.cjs`, plus `tests/live-ui.cjs` where present.
- v1/v2/v3/v4 ran 10/11/12/12 command groups respectively, all passing. Network tests used simulated local sensors and HTTP/WebSocket connections.
- Those checks did not replace a complete physical two-Pi, real-browser playthrough.

See the [historical progress record](../../docs/2026-12-02-status.md) for that day's hardware observations and remaining tasks.
