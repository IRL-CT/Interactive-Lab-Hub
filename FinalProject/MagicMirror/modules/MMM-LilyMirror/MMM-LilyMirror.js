/* MMM-LilyMirror
 * Shows the team's p5 visualizer (sketch/sketch.js, unmodified) full screen
 * and connects it to the Pi hardware:
 *
 *   GPIO buttons A/B   → pressA() / pressB() in the sketch
 *   camera thumbs up / down / open palm / fist → buttons A / B / C / D
 *   (menu: fist = Confident, thumbs up = Calm, open palm = Stretch)
 *   offline voice      → stands in for the browser speech API (sketch/mirror-bridge.js)
 *   getLedState()      → the real LED strip around the arch
 *
 * The flow (idle → menu → Confident / Calm), the text and the visuals all live in
 * the sketch. To pull a new version from the p5 editor:  ./update-sketch.sh
 * Keyboard A/B (and the sketch's H/L/F developer keys) work for testing.
 */

/* global Module, Log */

Module.register("MMM-LilyMirror", {
	defaults: {
		keyboard: true, // keys typed on the mirror are passed to the sketch
		ledPollMs: 50, // how often the LED colour is read from the sketch

		// hardware (see hardware/mirror_hw.py and hardware/voice_listener.py)
		hardware: {
			enabled: true,
			python: "python3", // config.js points this at hardware/.venv (has the Pi 5 NeoPixel driver)
			buttonA: 17, // BCM pin numbers, buttons wired to GND
			buttonB: 27,
			buttonC: null, // optional third button for Stretch, e.g. 22
			ledBackend: "auto", // "auto" | "neopixel" | "pi5neo" | "none"
			ledPin: "D18", // for the neopixel backend
			ledSpi: "/dev/spidev0.0", // for the pi5neo backend (GPIO10 / pin 19)
			ledCount: 75, // ~2.5 m × 30 LEDs/m
			ledMaxBrightness: 0.6, // keeps current within the 5 V 5 A supply
			// offline voice: faster-whisper + Silero VAD (same setup as Lab 3)
			voice: true,
			voicePython: "/home/pi/Interactive-Lab-Hub/Lab 3/.venv/bin/python",
			voiceModel: "tiny.en", // "base.en" is more accurate but slower
			mic: "USB", // part of the microphone's name (USB PnP Sound Device)
			// camera gestures: thumbs up = A, thumbs down = B (MediaPipe, same as Lab 5)
			gesture: true,
			gesturePython: "/home/pi/Interactive-Lab-Hub/Lab 5/.venv/bin/python",
			camera: "auto", // "auto" | "usb" | "pi"
			// monitor brightness set over HDMI at start: "max", 0-100, or null to leave it alone
			screenBrightness: "max"
		}
	},

	getStyles () {
		return [this.file("MMM-LilyMirror.css")];
	},

	start () {
		// config.js may override only a few keys of the nested options
		this.config.hardware = { ...this.defaults.hardware, ...this.config.hardware };
		this.frame = null;
		this.lastLed = "";

		// the sketch (inside the iframe) talks to the Pi through this object
		window.LilyMirrorHost = {
			voiceEnabled: !!this.config.hardware.voice,
			listen: (on) => this.sendSocketNotification("LM_LISTEN", { on })
		};

		this.sendSocketNotification("LM_INIT", this.config.hardware);

		if (this.config.keyboard) {
			// keys pressed while the mirror page (not the iframe) has focus
			document.addEventListener("keydown", (e) => {
				const w = this.sketchWindow();
				if (!w) return;
				const k = e.key.toLowerCase();
				if (k === "a" && w.pressA) w.pressA();
				else if (k === "b" && w.pressB) w.pressB();
				else if (k === "c" && w.pressC) w.pressC();
				else if (k === "d" && w.pressD) w.pressD();
				else if (["h", "l", "f", "r"].includes(k)) w.focus();
			});
		}

		setInterval(() => this.pollLed(), this.config.ledPollMs);
	},

	getDom () {
		if (this.frame) return this.frame.parentNode;
		const root = document.createElement("div");
		root.className = "lm-root";
		this.frame = document.createElement("iframe");
		this.frame.className = "lm-frame";
		this.frame.src = this.file("sketch/index.html");
		this.frame.setAttribute("allow", "autoplay; fullscreen");
		this.frame.addEventListener("load", () => this.frame.contentWindow.focus());
		root.appendChild(this.frame);
		return root;
	},

	sketchWindow () {
		return this.frame && this.frame.contentWindow;
	},

	socketNotificationReceived (notification, payload) {
		const w = this.sketchWindow();
		if (notification === "LM_BUTTON") {
			const fn = w && w["press" + payload.button];
			if (fn) fn();
		} else if (notification === "LM_TRANSCRIPT") {
			if (w && w.mirrorDeliverTranscript) w.mirrorDeliverTranscript(payload.text);
		} else if (notification === "LM_STATUS") {
			Log.info(`[MMM-LilyMirror] ${payload.message}`);
		}
	},

	pollLed () {
		const w = this.sketchWindow();
		if (!w || typeof w.getLedState !== "function") return;
		let s;
		try { s = w.getLedState(); } catch { return; }
		const fill = s.fill === undefined ? null : s.fill; // countdown: share of the strip lit
		const key = `${s.r},${s.g},${s.b},${s.brightness},${fill},${s.from}`;
		if (key === this.lastLed) return;
		this.lastLed = key;
		this.sendSocketNotification("LM_LED", { color: [s.r, s.g, s.b], brightness: s.brightness, fill, from: s.from || "both" });
	}
});
