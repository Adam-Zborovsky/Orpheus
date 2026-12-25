from threading import Event
from types import SimpleNamespace

import numpy as np
import pytest

from orpheus.audio import RingBuffer, SAMPLE_RATE as RATE
from orpheus.live import phrase_end
from test_controller import controller_factory, pump_until, qapp


def test_buffer_reads_forward_across_arbitrary_callback_boundaries():
    buffer = RingBuffer()
    audio = np.arange(RATE * 30, dtype=np.float32)
    for block in np.array_split(audio, 419):
        buffer.append(block)
    for start in (0, 123, 5 * RATE, 9 * RATE):
        np.testing.assert_array_equal(buffer.unread(start), audio[start:start + 24 * RATE])
    assert not buffer.unread(29 * RATE).size


def test_continuous_speech_has_bounded_wait():
    audio = np.ones(RATE * 6, dtype=np.float32)
    assert not phrase_end(audio[:-1])
    assert RATE * 4 <= phrase_end(audio) <= RATE * 6
    assert phrase_end(np.tile(audio, 3)) >= 16 * RATE


@pytest.mark.parametrize("blocked", [True, False])
def test_direct_typing_and_stop_during_decode(qapp, controller_factory, blocked):
    deps = controller_factory(history=True)
    app = deps["controller"]
    app._settings.live_typing = True
    app._settings.cleanup_enabled = True
    deps["cleanup"].run = lambda *args: pytest.fail("unexpected cleanup")
    transcriber = deps["transcriber"]
    transcriber.active_device = "cpu"
    entered, release = Event(), Event()
    audio = np.ones(RATE * 7, dtype=np.float32)
    audio[2 * RATE:3 * RATE] = 0
    audio[5 * RATE:6 * RATE] = 0
    deps["capture"].unread = lambda offset: audio[offset:3 * RATE if not offset else 6 * RATE]
    deps["capture"].stop = lambda: audio
    attempts = []

    def inject(text, **kwargs):
        attempts.append(text)
        assert kwargs["target"].hwnd == 1
        if blocked:
            raise RuntimeError("focus changed")

    def decode(samples, **kwargs):
        assert kwargs["fast"]
        transcriber.calls.append(samples)
        if len(transcriber.calls) == 2:
            entered.set()
            assert release.wait(3)
        return SimpleNamespace(text=["one", "two", "three"][len(transcriber.calls)-1])

    deps["injector"].inject = inject
    transcriber.transcribe = decode
    app.toggle()
    app._request_preview()
    assert pump_until(qapp, lambda: not app._preview_active if blocked else entered.is_set())
    assert attempts == ["one"]
    assert not deps["history"].rows
    try:
        if not blocked:
            app._request_preview()
            assert entered.wait(2)
        app.toggle()
    finally:
        release.set()
    assert pump_until(qapp, lambda: not app._threads)
    np.testing.assert_array_equal(np.concatenate(transcriber.calls), audio)
    expected = "one two" if blocked else "one two three"
    assert deps["history"].rows == [(expected, expected)]
    if blocked:
        assert attempts == ["one"]
        assert app.recoveries[0].final_text == expected
    else:
        assert attempts == ["one", " two", " three"]
        assert transcriber.calls[-1].size < 2 * RATE
