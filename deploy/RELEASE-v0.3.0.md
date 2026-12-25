# Orpheus v0.3.0

## Type while speaking

Choose **Settings → History and delivery → Dictation mode → Type while speaking**. Focus the destination field. Press the usual shortcut once to start and again to stop.

Orpheus transcribes phrases during recording and appends them using your selected text delivery method. It looks for pauses and uses larger batches when recognition falls behind. Stopping finishes any in-flight phrase and processes only unread audio. Slow machines can still have a backlog. Short recordings may finish before the first phrase is ready.

Keep the cursor in the original field. Orpheus checks the foreground window and process before insertion. It cannot detect every cursor move within the same app. If insertion fails, stop recording and review **Recover text / errors** before retrying. Previously inserted text stays in place.

Live typing skips LLM cleanup and saves a single transcript on completion when history is enabled. Punctuation and words near phrase boundaries may differ from a full pass. Choose **Preview while recording** for temporary captions with full transcription and optional cleanup on stop, or **Insert after stopping** for the original workflow.

Existing settings are preserved. Quit any running instance before launching the unsigned Windows executable.
