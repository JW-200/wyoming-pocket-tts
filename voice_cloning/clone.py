from __future__ import annotations

import argparse
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import scipy.io.wavfile
from pocket_tts import TTSModel, export_model_state
from pocket_tts.utils.config import CONFIGS_DIR

SAMPLE_DIRECTORY = Path(__file__).parent / "sample_voices"
RESULT_DIRECTORY = Path(__file__).parent / "results"
ENGLISH_MODELS = {
    "english_2026-10": "Standard (~100M parameters)",
    "english_2026-04_24l": "Large (24 layers, 1.3 GB of weights)",
    "english_18m_2026-10": "Small (18.2M parameters)",
    "english_7m_2026-10": "Smaller (6.9M parameters)",
    "english_2m_2026-10": "Smallest (1.9M parameters, experimental)",
}
TEST_TEXT = """
Testing voice output in three, two, one.
The rain taps softly against the window while a train rolls through the city at midnight.
A distant announcement echoes across the platform, and somewhere nearby, a coffee machine hums to life.
If every word sounds clear and natural, your text-to-speech setup is working perfectly.
"""


def choose_model() -> str:
    choices = {str(number): model for number, model in enumerate(ENGLISH_MODELS, start=1)}
    print("Choose an English Pocket TTS model size.")
    for number, model in choices.items():
        print(f"  {number}. {ENGLISH_MODELS[model]} [{model}]")

    while True:
        choice = input("Model number [1]: ").strip() or "1"
        if choice in choices:
            return choices[choice]
        print(f"Enter a number from 1 to {len(choices)}.")


def parse_sampler_decode_steps(value: str) -> int:
    try:
        steps = int(value)
        if steps > 0:
            return steps
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("sampler steps must be a positive whole number")


def prompt_sampler_decode_steps(parser: argparse.ArgumentParser) -> int | None:
    while True:
        try:
            choice = input("Sampler steps [1] (try 5 for higher quality): ").strip()
        except EOFError:
            parser.error("Pass --sampler-decode-steps when running without interactive input.")
        if not choice:
            return None
        try:
            return parse_sampler_decode_steps(choice)
        except argparse.ArgumentTypeError:
            print("Enter a positive whole number of sampler steps.")


def fetch_sample(filename: str | None = None) -> Path | None:
    if filename is not None:
        return SAMPLE_DIRECTORY / filename
    return min(SAMPLE_DIRECTORY.glob("*.wav"), default=None)


def clone_voice(file_path: Path, text: str, model: str, sampler_decode_steps: int = 1) -> Path:
    tts_model = TTSModel.load_model(language=model, sampler_decode_steps=sampler_decode_steps)
    voice_state = tts_model.get_state_for_audio_prompt(str(file_path))
    audio = tts_model.generate_audio(voice_state, text)

    output_dir = RESULT_DIRECTORY / model / file_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as temporary_dir:
        temporary_path = Path(temporary_dir)
        tensors_path = temporary_path / "model_state.safetensors"
        wav_path = temporary_path / "cloned_voice.wav"
        export_model_state(voice_state, tensors_path)
        scipy.io.wavfile.write(str(wav_path), tts_model.sample_rate, audio.numpy())
        wav_path.replace(output_dir / wav_path.name)
        tensors_path.replace(output_dir / tensors_path.name)
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Clone a reference WAV with Pocket TTS.")
    parser.add_argument(
        "sample", nargs="?", help="WAV filename in sample_voices, or an absolute path"
    )
    parser.add_argument(
        "--model", choices=ENGLISH_MODELS, help="Select a checkpoint without prompting"
    )
    parser.add_argument(
        "--sampler-decode-steps",
        type=parse_sampler_decode_steps,
        help="Select sampler steps for the WAV preview without prompting",
    )
    args = parser.parse_args()

    sample = fetch_sample(args.sample)
    if sample is None:
        parser.error(f"Add a reference WAV to {SAMPLE_DIRECTORY}.")
    if not sample.is_file():
        parser.error(f"Reference WAV not found: {sample}")

    try:
        model = args.model or choose_model()
    except EOFError:
        parser.error("Pass --model when running without interactive input.")

    if not (CONFIGS_DIR / f"{model}.yaml").is_file():
        parser.error(
            f"Pocket TTS {version('pocket-tts')} does not include {model}. "
            'Run python -m pip install "pocket-tts==4.0.1" "tokenizers==0.23.3" in this environment.'
        )

    sampler_decode_steps = args.sampler_decode_steps or prompt_sampler_decode_steps(parser) or 1
    print(f"Using {model} with {sampler_decode_steps} sampler steps and reference WAV {sample}")
    output_dir = clone_voice(sample, TEST_TEXT, model, sampler_decode_steps)
    print(f"Voice state saved to {output_dir / 'model_state.safetensors'}")
    print(f"Preview saved to {output_dir / 'cloned_voice.wav'}")


if __name__ == "__main__":
    main()
