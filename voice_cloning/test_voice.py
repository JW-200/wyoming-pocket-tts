import argparse
from pathlib import Path

import scipy.io.wavfile
from pocket_tts import TTSModel

if __package__:
    from .clone import parse_sampler_decode_steps, prompt_sampler_decode_steps
else:
    from clone import parse_sampler_decode_steps, prompt_sampler_decode_steps

RESULT_DIRECTORY = Path(__file__).parent / "results"
TEST_TEXT = """
Smart home assistant online and fully caffeinated.
Good morning! I have opened the blinds, started warming the kitchen lights, and detected exactly one human pretending not to be awake yet.
The robot vacuum has escaped its docking station and is now exploring the hallway with great confidence.
Your fridge would also like to remind you that buying vegetables was an optimistic decision.
Meanwhile, rain clouds are approaching, the coffee machine is ready for duty, and your favorite playlist is standing by.
"""


def generate_audio(
    tensor_paths: list[Path],
    text: str,
    model: str | None = None,
    sampler_decode_steps: int | None = None,
) -> None:
    if not tensor_paths:
        return

    options = {}
    output_name = "test_audio.wav"
    if sampler_decode_steps is not None:
        options["sampler_decode_steps"] = sampler_decode_steps
        output_name = f"test_audio_{sampler_decode_steps}_steps.wav"
    tts_model = TTSModel.load_model(language=model, **options)
    for tensor_path in tensor_paths:
        output_path = tensor_path.with_name(output_name)
        voice_state = tts_model.get_state_for_audio_prompt(str(tensor_path))
        audio = tts_model.generate_audio(voice_state, text)
        scipy.io.wavfile.write(str(output_path), tts_model.sample_rate, audio.numpy())


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate test audio from exported Pocket TTS voices.")
    parser.add_argument(
        "--sampler-decode-steps",
        type=parse_sampler_decode_steps,
        help="Select sampler steps for test audio without prompting",
    )
    args = parser.parse_args()
    sampler_decode_steps = args.sampler_decode_steps or prompt_sampler_decode_steps(parser)

    for model_dir in sorted(RESULT_DIRECTORY.glob("*")):
        exports = sorted(model_dir.glob("*/model_state.safetensors"))
        generate_audio(exports, TEST_TEXT, model_dir.name, sampler_decode_steps)

    generate_audio(
        sorted(RESULT_DIRECTORY.glob("*/model_state.safetensors")),
        TEST_TEXT,
        sampler_decode_steps=sampler_decode_steps,
    )


if __name__ == "__main__":
    main()
