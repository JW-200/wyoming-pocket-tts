import logging
import threading
from typing import Generator
from pocket_tts import TTSModel

from utils import ALL_VOICES, voice_languages
from const import (
    DEFAULT_VOICE,
    MODEL_LANGUAGE,
    QUANTIZE,
    SAMPLER_DECODE_STEPS,
    VOLUME
)

_LOGGER = logging.getLogger(__name__)

class PocketTTSWrapper:
    def __init__(self, preload_model: bool, preload_voices: list) -> None:
        self._models: dict[str | None, TTSModel] = {}
        self._voice_states: dict[str, dict] = {}
        self._state_lock = threading.RLock()
        
        if preload_model:
            self.get_model(DEFAULT_VOICE)

        if preload_voices:
            self._preload_voice_states(preload_voices)
        
    def _model_language(self, voice_name: str) -> str | None:
        # Custom voice states must use the checkpoint they were exported with.
        if voice_name not in ALL_VOICES or voice_name.startswith("(Custom) "):
            return MODEL_LANGUAGE
        language = {"en": "english", "de": "german", "fr": "french",
                    "it": "italian", "es": "spanish", "pt": "portuguese"}[voice_languages(voice_name)[0]]
        if MODEL_LANGUAGE and (MODEL_LANGUAGE == language or MODEL_LANGUAGE.startswith(language + "_")):
            return MODEL_LANGUAGE
        return language

    def _preload_model(self, language: str | None) -> TTSModel:
        """Load a model for the requested language."""
        options = {}
        if SAMPLER_DECODE_STEPS is not None:
            options["sampler_decode_steps"] = SAMPLER_DECODE_STEPS
        return TTSModel.load_model(language=language, quantize=QUANTIZE, **options)

    def _preload_voice_states(self, voices: list) -> None:
        """Pre-load voice states for a list of voices."""
        for voice_name in voices:
            if voice_name not in ALL_VOICES:
                raise ValueError(f"Unknown voice for pre-loading: {voice_name}")

            prompt = ALL_VOICES.get(voice_name, DEFAULT_VOICE)
            self._voice_states[voice_name] = self.get_model(voice_name).get_state_for_audio_prompt(prompt)

    def get_model(self, voice_name: str = DEFAULT_VOICE) -> TTSModel:
        """Get the model associated with a voice, loading it if necessary."""
        with self._state_lock:
            language = self._model_language(voice_name)
            if language not in self._models:
                self._models[language] = self._preload_model(language)
            return self._models[language]
    
    def get_voice_state(self, voice_name: str) -> dict:
        """Get or load voice state for given voice."""
        with self._state_lock:
            if voice_name not in self._voice_states:
                prompt = ALL_VOICES.get(voice_name, DEFAULT_VOICE)
                self._voice_states[voice_name] = self.get_model(voice_name).get_state_for_audio_prompt(prompt)

            return self._voice_states[voice_name]
    
    def synthesize(self, text: str, voice_name: str) -> Generator[bytes, None, None]:
        """Synthesize audio for given text and voice as a generator."""
        with self._state_lock:
            voice_state = self.get_voice_state(voice_name)
            try:
                for audio_chunk in self.get_model(voice_name).generate_audio_stream(voice_state, text):
                    audio_array = audio_chunk.detach().cpu().numpy() * VOLUME
                    audio_bytes = (audio_array.clip(-1.0, 1.0) * 32767).astype("int16").tobytes()
                    yield audio_bytes
            except Exception as e:
                _LOGGER.error(f"Error during synthesis: {e}", exc_info=True)
