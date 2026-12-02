"""Exercise the production PCM playback visualization path without audio hardware.

Synthetic PCM fixtures validate amplitude extraction and timing, not acoustic
speaker/visual synchronization. The output stream and network synthesis are
replaced; _play_audio and the local voice service's queueing code are real.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
import sys
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import numpy as np

MARKLV = str(Path(__file__).resolve().parents[1] / "app" / "marklv")
if MARKLV not in sys.path:
    sys.path.insert(0, MARKLV)

from app.marklv import main as runtime
from app.marklv.core.gemini_voice import GeminiVoiceService


class _AudioUI:
    muted = False

    def __init__(self):
        self.states = []
        self.schedules = []
        self.levels = []
        self.short_schedules = []
        self.clears = 0

    def set_state(self, state):
        self.states.append(state)

    def push_visemes(self, frames, hop, at):
        self.schedules.append((frames, hop, at))

    def set_audio_level(self, level):
        self.levels.append(level)

    def push_playback_level(self, level, duration, at):
        self.short_schedules.append((level, duration, at))

    def clear_playback_visuals(self):
        self.clears += 1

    def write_log(self, text):
        pass


class _Stream:
    latency = 0.2

    def __init__(self):
        self.writes = []
        self.started = self.stopped = self.closed = False

    def start(self):
        self.started = True

    def write(self, data):
        self.writes.append(data)

    def stop(self):
        self.stopped = True

    def close(self):
        self.closed = True


class _ScriptedQueue:
    def __init__(self, items):
        self.items = list(items)

    async def get(self):
        if not self.items:
            raise asyncio.CancelledError()
        item = self.items.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def get_nowait(self):
        # Preserve test batch boundaries; each scripted item is one device write.
        raise asyncio.QueueEmpty()

    def empty(self):
        return not any(isinstance(item, bytes) for item in self.items)


class PlaybackVisualizationTests(unittest.IsolatedAsyncioTestCase):
    def _host(self, items):
        host = runtime.JarvisLive.__new__(runtime.JarvisLive)
        host.ui = _AudioUI()
        host.audio_in_queue = _ScriptedQueue(items)
        host._turn_done_event = asyncio.Event()
        host._speaking_lock = threading.Lock()
        host._is_speaking = False
        host._out_latency = .2
        host._out_level = 0.0
        host._tail_until = 0.0
        host._play_cursor = 0.0
        host._echo = Mock()
        host._visemes = runtime.VisemeStream()
        host._engine = None
        return host

    async def _play(self, host):
        stream = _Stream()

        async def run_off_thread(function, *args):
            return function(*args)

        with (
            patch.object(runtime, "get_output_device", return_value=""),
            patch.object(runtime.audio_devices, "resolve", return_value=None),
            patch.object(runtime.sd, "RawOutputStream", return_value=stream),
            patch.object(runtime.time, "time", return_value=1000.0),
            patch.object(runtime.asyncio, "to_thread", side_effect=run_off_thread) as off_thread,
        ):
            with self.assertRaises(asyncio.CancelledError):
                await host._play_audio()
        self.assertTrue(stream.started and stream.stopped and stream.closed)
        self.assertFalse(host._is_speaking)
        self.assertEqual(off_thread.call_count, len(stream.writes))
        return stream

    async def test_live_pcm_preserves_samples_and_schedules_real_amplitude(self):
        quiet = np.full(2400, 314, dtype=np.int16).tobytes()
        loud = np.full(2400, 2092, dtype=np.int16).tobytes()
        host = self._host([quiet, loud])
        stream = await self._play(host)
        self.assertEqual(stream.writes, [quiet, loud])
        self.assertEqual(len(host.ui.schedules), 2)
        first, second = host.ui.schedules
        self.assertAlmostEqual(first[1], .020)
        self.assertAlmostEqual(second[2] - first[2], .100)
        self.assertAlmostEqual(first[2], 1000.0 + runtime._FIRST_SOUND)
        self.assertTrue(all(abs(frame[0] - .1) < 1e-6 for frame in first[0]))
        self.assertTrue(all(abs(frame[0] - .8) < 1e-6 for frame in second[0]))

    async def test_silent_pcm_has_no_invented_energy(self):
        pcm = np.zeros(2400, dtype=np.int16).tobytes()
        host = self._host([pcm])
        await self._play(host)
        self.assertTrue(host.ui.schedules)
        self.assertTrue(all(level == 0.0 for level, _, _ in host.ui.schedules[0][0]))

    async def test_short_pcm_gets_real_timed_level_without_spectral_frames(self):
        pcm = np.full(240, 1330, dtype=np.int16).tobytes()
        host = self._host([pcm])
        await self._play(host)
        self.assertEqual(host.ui.schedules, [])
        level, duration, at = host.ui.short_schedules[0]
        self.assertAlmostEqual(level, .5)
        self.assertAlmostEqual(duration, .010)
        self.assertAlmostEqual(at, 1000.0 + runtime._FIRST_SOUND)
        self.assertEqual(host.ui.levels, [level])

    async def test_no_pcm_never_activates_speaking_or_visual_schedule(self):
        host = self._host([])
        stream = await self._play(host)
        self.assertEqual(stream.writes, [])
        self.assertNotIn("SPEAKING", host.ui.states)
        self.assertEqual(host.ui.schedules, [])
        self.assertEqual(host.ui.short_schedules, [])

    async def test_normal_completion_preserves_audible_tail_schedule(self):
        pcm = np.full(2400, 1000, dtype=np.int16).tobytes()
        host = self._host([pcm, asyncio.TimeoutError()])
        host._turn_done_event.set()
        await self._play(host)
        self.assertFalse(host._turn_done_event.is_set())
        self.assertEqual(host.ui.clears, 0)
        self.assertEqual(host.ui.states[-1], "LISTENING")

    async def test_local_tts_uses_the_same_pcm_visualization_path(self):
        pcm = np.full(4800, 1330, dtype=np.int16).tobytes()
        voice = GeminiVoiceService(client=Mock())
        voice._tts = SimpleNamespace(synthesize=AsyncMock(return_value=pcm))
        queue = asyncio.Queue()
        done = asyncio.Event()
        self.assertTrue(await voice.speak("A local reply", queue, done))
        voice._tts.synthesize.assert_awaited_once_with("A local reply")
        chunks = []
        while not queue.empty():
            chunks.append(queue.get_nowait())
        host = self._host(chunks)
        stream = await self._play(host)
        self.assertEqual(b"".join(stream.writes), pcm)
        self.assertTrue(host.ui.schedules)
        self.assertTrue(all(abs(frame[0] - .5) < 1e-6
                            for frames, _, _ in host.ui.schedules for frame in frames))

    def test_explicit_interrupt_clears_queued_visuals(self):
        host = self._host([])
        host.interrupt()
        self.assertEqual(host.ui.clears, 1)
        self.assertEqual(host._play_cursor, 0.0)
        self.assertFalse(host._is_speaking)


if __name__ == "__main__":
    unittest.main()
