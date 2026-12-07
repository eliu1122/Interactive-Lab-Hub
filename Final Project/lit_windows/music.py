"""Play the shared study track at the position announced by the two houses."""
import subprocess
import wave
from pathlib import Path

TRACK = Path(__file__).with_name("After the Rain.wav")


class Music:
    def __init__(self, track=TRACK):
        self.track = track
        self.start = 0
        self.player = None
        try:
            with wave.open(str(track)) as audio:
                self.duration = audio.getnframes() / audio.getframerate()
        except (OSError, wave.Error) as exc:
            self.duration = 0
            print(f"[music] track unavailable: {exc}", flush=True)

    def current(self, start, now):
        return start > 0 and -1 <= now - start / 1000 < self.duration

    def stop(self):
        if self.player and self.player.poll() is None:
            self.player.terminate()
            try:
                self.player.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.player.kill()
                self.player.wait()
        self.player = None

    def update(self, start, now):
        if self.player and self.player.poll() is not None:
            print(f"[music] player exited ({self.player.returncode})", flush=True)
            self.player = None
        if self.start == start:
            return
        self.stop()
        self.start = start
        if self.current(start, now):
            offset = max(0, now - start / 1000)
            try:
                self.player = subprocess.Popen([
                    "ffplay", "-nodisp", "-autoexit", "-loglevel", "error",
                    "-ss", f"{offset:.3f}", "-volume", "65", str(self.track)
                ], stdin=subprocess.DEVNULL)
                print(f"[music] playing from {offset:.1f}s", flush=True)
            except OSError as exc:
                print(f"[music] player unavailable: {exc}", flush=True)
