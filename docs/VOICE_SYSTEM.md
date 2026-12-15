# Voice

**Voice off** mutes microphone input across wake, stop, shortcuts, Talk and Live. Speak replies is independent. Enable Voice and tap Talk for conversation. Turn off Conversation mode for two-tap dictation. Automatic commands wait for 1.8 seconds of quiet. A continuous wake phrase reaching 30 seconds or a conversational turn reaching 60 seconds without a pause is discarded.

Ronnie uses local 16 kHz Whisper recognition. Balanced prefers Small, Accurate prefers Medium and Fast uses Tiny. Models are loaded from models beside the executable or the local Systran Hugging Face cache. Larger modes fall back to smaller available models. Auto checks detected speech and prompts Hindi speech in Devanagari. For short Hindi phrases try Settings → Voice → Recognition → Hindi.

Choose Piper for installed local Hindi and English voices or Windows for installed SAPI voices.

## Wake word

Settings → Voice → Wake word “Ronnie” is off by default. When on, the microphone stays open while Ronnie is idle; the tray tooltip says “listening for Ronnie”. Say “Ronnie” or “Hey Ronnie” to start a voice command, or say the task in one breath: “Ronnie, volume up”. The name must open the phrase, so mentioning Ronnie mid-sentence does not trigger it. Hindi “रोनी” works too.

Audio stays in RAM. The wake listener uses the selected recognizer on bursts louder than ambient noise. A television or nearby conversation may still trigger it. Leave Wake word off for manual activation.

## Stop by voice

Settings → Voice → Stop by voice is off by default. When on, the microphone listens while Ronnie is working or speaking, except while Ronnie is recording your own words. Say “stop”, “cancel this”, “abort that”, “close this”, “never mind”, “ruko”, “bas karo” or “बंद करो” to cancel the task and silence speech, as the Stop button does. The whole phrase must be a stop request, so Ronnie's own speech or a sentence such as “the bus stop is near” does not count. Bursts longer than four seconds are skipped without transcribing.

## GPU inference on Windows

Ronnie requests all Llama 3.2 3B layers on the GPU with a 4096-token context for local replies, routing and warmup. Other model sizes keep Ollama's automatic placement. Run `ollama ps` during inference to verify placement.

Whisper uses CUDA with int8 weights and FP16 computation if supported. It can load CUDA 12 cuBLAS from the standard local Ollama installation. Recognition falls back to CPU if initialization or decoding fails. Windows speech uses SAPI. Piper caches English and Hindi voices and synthesizes on three CPU threads. One chunk is prepared ahead during playback. Sentence boundaries separate English from Hindi. Whisper starts a provisional local transcript after 0.8 seconds of quiet and discards it if speech resumes. No action is dispatched until the full 1.8-second pause or an explicit finish.

Run `Ronnie.exe --smoke --check-gpu` to verify recognition and both voice providers with synthetic audio. See `%LOCALAPPDATA%\Ronnie QA\smoke.log` for results.
