/* mirror-bridge.js — loaded BEFORE sketch.js so the sketch runs unmodified.
 *
 * The p5 sketch listens with the browser's Web Speech API, which doesn't work
 * inside MagicMirror's Electron (it needs Google's cloud service). This file
 * puts a stand-in `SpeechRecognition` in its place that gets transcripts from
 * the Pi's offline recogniser instead (hardware/voice_listener.py, faster-whisper).
 * The sketch's own matching (`accept` lists) still decides what counts.
 *
 * Opened on its own (not inside MagicMirror), the page keeps the browser's
 * real speech API, so it still behaves like the p5 editor version.
 */
(function () {
	const host = window.parent !== window ? window.parent.LilyMirrorHost : null;
	if (!host) return;

	if (!host.voiceEnabled) {
		// no recogniser: the sketch shows "Say it out loud, then press A"
		window.SpeechRecognition = undefined;
		window.webkitSpeechRecognition = undefined;
		return;
	}

	const live = new Set();

	class MirrorSpeechRecognition {
		constructor () {
			this.continuous = false;
			this.interimResults = false;
			this.lang = "en-US";
			this.onstart = this.onresult = this.onerror = this.onend = null;
			this._results = [];
			this._running = false;
		}

		start () {
			if (this._running) throw new DOMException("already started", "InvalidStateError");
			this._running = true;
			this._results = [];
			live.add(this);
			host.listen(true);
			setTimeout(() => this.onstart && this.onstart({}), 0);
		}

		stop () {
			if (!this._running) return;
			this._running = false;
			live.delete(this);
			if (live.size === 0) host.listen(false);
			setTimeout(() => this.onend && this.onend({}), 0);
		}

		abort () { this.stop(); }

		_deliver (text) {
			const alt = { transcript: text, confidence: 1 };
			const result = [alt];
			result.isFinal = true;
			result.item = (i) => result[i];
			this._results.push(result);
			if (this.onresult) this.onresult({ resultIndex: this._results.length - 1, results: this._results });
		}
	}

	window.SpeechRecognition = MirrorSpeechRecognition;
	window.webkitSpeechRecognition = MirrorSpeechRecognition;

	// called by the MagicMirror module with each phrase the Pi heard
	window.mirrorDeliverTranscript = (text) => live.forEach((r) => r._deliver(text));
}());

// make sure the bundled font is ready before the canvas draws text
if (document.fonts) {
	document.fonts.load('40px "Cormorant Garamond"');
	document.fonts.load('italic 40px "Cormorant Garamond"');
}
