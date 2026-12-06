/* MMM-LilyMirror node_helper
 * Runs two Python helpers and relays JSON-line messages:
 *   hardware/mirror_hw.py      buttons + LED strip   (system python3: gpiozero)
 *   hardware/voice_listener.py offline speech        (Lab 3 venv: faster-whisper + Silero VAD)
 *   hardware/gesture_listener.py camera thumbs up/down (Lab 5 venv: MediaPipe hands) → buttons A/B
 *
 *   python → mirror : {"type":"button","button":"A"} | {"type":"transcript","text":"I am loved"} | {"type":"status",...}
 *   mirror → python : {"cmd":"led","color":[r,g,b],"brightness":0..1} | {"cmd":"listen","on":true|false}
 */

const { spawn, execFile } = require("node:child_process");
const path = require("node:path");
const readline = require("node:readline");
const Log = require("logger");
const NodeHelper = require("node_helper");

module.exports = NodeHelper.create({
	start () {
		this.procs = {}; // name -> child process
		this.restarts = {};
		this.hw = null;
		this.lastLed = null;
		this.listening = false;
	},

	socketNotificationReceived (notification, payload) {
		if (notification === "LM_INIT") {
			if (this.hw) return; // already running (page reload)
			this.hw = payload;
			this.setScreenBrightness();
			if (payload.enabled) this.launch("hardware");
			if (payload.voice) this.launch("voice");
			if (payload.gesture) this.launch("gesture");
		} else if (notification === "LM_LED") {
			this.lastLed = payload;
			this.send("hardware", { cmd: "led", ...payload });
		} else if (notification === "LM_LISTEN") {
			this.listening = !!payload.on;
			this.send("voice", { cmd: "listen", on: this.listening });
		}
	},

	// monitor brightness over HDMI (DDC/CI) so the picture shows through the mirror
	setScreenBrightness () {
		const level = this.hw.screenBrightness === undefined ? "max" : this.hw.screenBrightness;
		if (level === null) return;
		const args = [path.join(__dirname, "hardware", "screen_brightness.py")];
		if (level !== "max") args.push("--brightness", String(level));
		execFile("python3", args, (err, stdout, stderr) => {
			if (err) Log.warn(`[MMM-LilyMirror] screen brightness: ${(stderr || err.message).trim()}`);
			else Log.info(`[MMM-LilyMirror] screen brightness: ${stdout.trim()}`);
		});
	},

	command (name) {
		const hw = this.hw;
		const dir = path.join(__dirname, "hardware");
		if (name === "hardware") {
			return [hw.python, ["-u", path.join(dir, "mirror_hw.py"),
				"--button-a", String(hw.buttonA),
				"--button-b", String(hw.buttonB),
				...(hw.buttonC ? ["--button-c", String(hw.buttonC)] : []),
				"--led-backend", hw.ledBackend,
				"--led-pin", hw.ledPin,
				"--led-spi", hw.ledSpi,
				"--led-count", String(hw.ledCount),
				"--led-max", String(hw.ledMaxBrightness)]];
		}
		if (name === "gesture") {
			return [hw.gesturePython, ["-u", path.join(dir, "gesture_listener.py"),
				"--camera", hw.camera]];
		}
		return [hw.voicePython, ["-u", path.join(dir, "voice_listener.py"),
			"--model", hw.voiceModel,
			"--mic", hw.mic]];
	},

	launch (name) {
		const [cmd, args] = this.command(name);
		Log.info(`[MMM-LilyMirror] starting ${name}: ${cmd} ${args.join(" ")}`);
		const proc = spawn(cmd, args, { stdio: ["pipe", "pipe", "pipe"] });
		this.procs[name] = proc;

		readline.createInterface({ input: proc.stdout }).on("line", (line) => {
			let msg;
			try { msg = JSON.parse(line); } catch { return Log.log(`[MMM-LilyMirror] ${name}: ${line}`); }
			if (msg.type === "button") this.sendSocketNotification("LM_BUTTON", { button: msg.button });
			else if (msg.type === "transcript") this.sendSocketNotification("LM_TRANSCRIPT", { text: msg.text });
			else if (msg.type === "status") {
				Log.info(`[MMM-LilyMirror] ${msg.message}`);
				this.sendSocketNotification("LM_STATUS", msg);
			}
		});
		readline.createInterface({ input: proc.stderr }).on("line", (line) => Log.warn(`[MMM-LilyMirror] ${name}: ${line}`));

		proc.on("error", (err) => Log.error(`[MMM-LilyMirror] could not start ${name}: ${err.message}`));
		proc.on("exit", (code) => {
			Log.warn(`[MMM-LilyMirror] ${name} exited (${code})`);
			delete this.procs[name];
			const n = (this.restarts[name] || 0) + 1;
			this.restarts[name] = n;
			if (n <= 5) {
				setTimeout(() => {
					this.launch(name);
					if (name === "hardware" && this.lastLed) this.send(name, { cmd: "led", ...this.lastLed });
					if (name === "voice" && this.listening) this.send(name, { cmd: "listen", on: true });
				}, 3000 * n);
			}
		});
	},

	send (name, obj) {
		const proc = this.procs[name];
		if (proc && proc.stdin.writable) proc.stdin.write(`${JSON.stringify(obj)}\n`);
	},

	stop () {
		Object.values(this.procs).forEach((p) => p.kill());
	}
});
