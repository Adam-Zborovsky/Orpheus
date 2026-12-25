"""Append-only dictation. One worker owns a session's cursor at a time."""
from dataclasses import dataclass, field

import numpy as np

from .audio import SAMPLE_RATE


def phrase_end(audio: np.ndarray) -> int:
    """Prefer a 180 ms pause. At six seconds cut at a low-energy frame."""
    frame = SAMPLE_RATE // 50
    count = audio.size // frame
    if count < 100:
        return 0
    frames = audio[:count * frame].reshape(count, frame)
    power = np.mean(frames ** 2, axis=1)
    quiet = power < max(0.003 ** 2, power.max() * 0.001)
    pauses = np.flatnonzero(np.convolve(quiet.astype(int), np.ones(9), 'valid') == 9)
    if pauses.size and pauses[-1] >= max(70, count - 100):
        return int(pauses[-1] + 5) * frame
    if count < 300:
        return 0
    return int(count - 100 + np.argmin(power[-100:])) * frame


@dataclass
class LiveWriter:
    cursor: int = 0
    parts: list[str] = field(default_factory=list)
    blocked: bool = False
    partial: bool = False

    def append(self, audio, session, transcriber, injector):
        if not audio.size or session.cancel.is_set():
            return
        text = transcriber.transcribe(
            audio, language_mode=session.settings.language,
            vocabulary=session.settings.vocabulary, fast=True).text.strip()
        self.cursor += audio.size
        if not text or session.cancel.is_set():
            return
        prefix = " " if self.parts and text[0] not in ".,!?;:،؟" else ""
        self.parts.append(prefix + text)
        if self.blocked:
            return
        try:
            injector.inject(self.parts[-1])
            self.partial = True
        except Exception as exc:
            # Never resume typing after a focus change or uncertain insertion.
            self.blocked = True
            self.partial |= bool(getattr(exc, "partial", False))
