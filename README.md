# Wyoming Pocket-TTS

Simple Wyoming TTS server using Pocket-TTS.

## Steps

1. **Run container**
    - Run:
        `docker run --rm -p 10300:10300 ghcr.io/jw-200/wyoming-pocket-tts:0.0.4`

2. **Use custom voices (optional) ([see more](https://github.com/JW-200/wyoming-pocket-tts/blob/main/voice_cloning/CLONING.md))**
    - Put `.safetensors` files in a local folder (example: `./custom_voices`)
    - Run with volume mount:
        `docker run --rm -p 10300:10300 -e VOICE_DIR=/app/custom_voices -v ${PWD}/custom_voices:/app/custom_voices ghcr.io/jw-200/wyoming-pocket-tts:0.0.4`
    - Voice name format is: `(Custom) <file_name_without_extension>`

3. **Connect from Home Assistant**
    - Add Wyoming integration
    - Host: your Docker host IP
    - Port: `10300`

## Environment Variables

- `WYOMING_HOST` (default: `0.0.0.0`) - Bind address inside the container.
- `WYOMING_PORT` (default: `10300`) - Wyoming TCP port to expose.
- `DEFAULT_VOICE` (default: `(Predefined) Alba (en)`) - Voice used when the client does not request one. ([find other voices](https://github.com/JW-200/wyoming-pocket-tts/blob/main/src/const.py))
- `VOICE_DIR` (default: `/app/custom_voices/`) - Folder scanned for custom `.safetensors` voices.
- `PRELOAD_VOICES` (default: same as `DEFAULT_VOICE`) - Comma-separated voice names to preload at startup.
- `MODEL_LANGUAGE` (default: Pocket TTS's default checkpoint for custom voices) - Checkpoint used for custom voices and predefined voices of the matching language, for example `english_2026-04_24l` or `german_24l`. Predefined voices in other languages use their own default language model. Custom voice states must use the checkpoint they were exported with.
- `SAMPLER_DECODE_STEPS` (default: Pocket TTS's default, currently `1`) - Set to a positive integer such as `5` to try additional synthesis steps. Checkpoints with multistep samplers can sound different and take longer to generate. Available in images built from this checkout.
- `QUANTIZE` (default: `false`) - Enable CPU dynamic int8 model quantization with `-e QUANTIZE=true`.
- `VOLUME` (default: `1.0`) - Output gain multiplier.
- `LOG_LEVEL` (default: `INFO`) - Logging verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`).
- `ZEROCONF` (default: `pocket-tts`) - Zeroconf service name shown to Home Assistant discovery.

Predefined voices automatically load their corresponding language model.