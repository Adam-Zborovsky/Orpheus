"""Live preview workers share the controller's bounded job lifecycle."""
from threading import Event

import numpy as np
import pytest

from test_controller import controller_factory, pump_until, qapp


@pytest.fixture
def live_controller(controller_factory):
    record = controller_factory(history=True)
    controller = record["controller"]
    controller._settings.live_transcription = True
    controller._settings.language = "en"
    record["transcriber"].active_device = "cpu"
    record["capture"].preview_snapshot = lambda: (16000, np.ones(4, dtype=np.float32))
    updates = []
    controller.live_preview.connect(updates.append)
    return record, updates


def test_live_preview_only_samples_new_audio_and_uses_recording_language(qapp, live_controller):
    record, updates = live_controller
    controller, transcriber = record["controller"], record["transcriber"]
    calls = []

    def preview(audio, language):
        calls.append((audio.tolist(), language))
        return "draft"

    transcriber.preview = preview
    controller.toggle()
    assert controller._preview_timer.isActive()
    controller._request_preview()
    assert pump_until(qapp, lambda: updates == ["draft"])
    controller._request_preview()
    assert calls == [([1.0] * 4, "en")]
    assert not transcriber.calls
    assert not record["history"].rows
    assert not record["injector"].injected
    controller.toggle()
    assert updates == ["draft", ""]
    assert not controller._preview_timer.isActive()
    assert pump_until(qapp, lambda: not controller._threads)
    assert len(transcriber.calls) == 1
    assert transcriber.calls[0].size == 8
    assert record["injector"].injected == ["hello world"]


def test_stop_waits_for_single_in_flight_preview_then_transcribes_full_recording(
        qapp, live_controller):
    record, updates = live_controller
    controller, transcriber = record["controller"], record["transcriber"]
    entered, release = Event(), Event()
    calls = []

    def preview(audio, language):
        calls.append(audio)
        entered.set()
        assert release.wait(2)
        return "stale draft"

    transcriber.preview = preview
    controller.toggle()
    controller._request_preview()
    try:
        assert entered.wait(2)
        record["capture"].preview_snapshot = lambda: (32000, np.ones(4))
        controller._request_preview()
        controller.toggle()
        assert updates == [""]
        assert len(calls) == 1
        assert not transcriber.calls
    finally:
        release.set()
    assert pump_until(qapp, lambda: not controller._threads)
    assert updates == [""]
    assert len(transcriber.calls) == 1
    assert transcriber.calls[0].size == 8
    assert record["history"].rows == [("hello world", "hello world")]
    assert record["injector"].injected == ["hello world"]


def test_preview_skips_unloaded_model_and_failure_preserves_final_dictation(qapp, live_controller):
    record, updates = live_controller
    controller, transcriber = record["controller"], record["transcriber"]
    transcriber.active_device = None
    failures = []

    def preview(audio, language):
        failures.append("failed")
        raise RuntimeError("preview inference failed")

    transcriber.preview = preview
    controller.toggle()
    controller._request_preview()
    assert not controller._threads
    transcriber.active_device = "cpu"
    controller._request_preview()
    assert pump_until(qapp, lambda: failures and not controller._threads)
    assert updates == [""]
    assert not controller.last_error
    assert not controller._preview_timer.isActive()
    controller.toggle()
    assert pump_until(qapp, lambda: not controller._threads)
    assert record["injector"].injected == ["hello world"]
