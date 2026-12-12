# Voice Cloning

## Steps

1. Install the cloning dependencies with `python -m pip install "pocket-tts==4.0.1" scipy`. Use the same Python environment to install Pocket TTS and run `clone.py`. For the repo's Windows `.venv`, run `uv pip install --python .\.venv\Scripts\python.exe "pocket-tts==4.0.1" scipy` from the repo root. Accept the terms on the [Kyutai model page](https://huggingface.co/kyutai/pocket-tts) and sign in locally with `uvx hf auth login` to download the cloning weights.
2. Put 10–30 seconds of clean speech in a `.wav` file in `sample_voices/`.
3. Run `python clone.py` from this directory. Choose a model size from the prompt or press Enter for the standard English checkpoint. With multiple samples, pass the filename, for example `python clone.py my_voice.wav`.
4. Find `model_state.safetensors` and the `cloned_voice.wav` preview in `results/<checkpoint>/<sample>/`. Run `python test_voice.py` to generate test audio next to each export using its checkpoint. The test script uses the installed Pocket TTS default for older exports directly in `results/<sample>/`. Use the original Pocket TTS environment to test an older export if its default checkpoint has changed.

## English model sizes

| Size | Checkpoint |
| --- | --- |
| Standard (~100M parameters) | `english_2026-10` |
| Large (24 layers, 1.3 GB of weights) | `english_2026-04_24l` |
| Small (18.2M parameters) | `english_18m_2026-10` |
| Smaller (6.9M parameters) | `english_7m_2026-10` |
| Smallest (1.9M parameters, experimental) | `english_2m_2026-10` |

The large option uses Kyutai's [pretrained English teacher](https://huggingface.co/kyutai/pocket-tts/tree/main/languages/english_2026-04_24l). It takes more time and memory to synthesize speech. Compare its preview with the standard model to hear which works better for your reference. To select it directly, run `python clone.py my_voice.wav --model english_2026-04_24l`.

## Audio quality

Both `clone.py` and `test_voice.py` ask how many sampler steps to use. Press Enter for the default of 1, or enter 5 to try a higher quality setting. The test script writes `test_audio.wav` when you press Enter and `test_audio_5_steps.wav` when you enter 5. Pass `--sampler-decode-steps 5` to either script to skip this prompt.

The standard and large English checkpoints support additional sampler steps. The small checkpoints in the menu use single-step samplers. More steps take longer and keep the output at Pocket TTS's native 24 kHz. Set `SAMPLER_DECODE_STEPS=5` on the Wyoming server to use the same setting during playback. You can use the existing `.safetensors` voice state.

## Serve the clone in Wyoming

Copy the exported `.safetensors` file to your server's `VOICE_DIR` and rename it to the desired voice name, for example `my_voice.safetensors`. Set the server's `MODEL_LANGUAGE` to the checkpoint used for the export and `DEFAULT_VOICE` to `(Custom) my_voice`. Keep exports from the selected checkpoint together in that server's voice directory. Use a Wyoming image built from this checkout for `MODEL_LANGUAGE` support.
