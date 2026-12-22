import asyncio
import logging
import time
import threading
from contextlib import aclosing, closing
from queue import Empty, Full, Queue
from typing import AsyncIterator, Optional

import emoji
from sentence_stream  import SentenceBoundaryDetector
from wyoming.audio import AudioChunk, AudioStart, AudioStop
from wyoming.event import async_write_event
from wyoming.error import Error
from wyoming.info import Describe
from wyoming.server import AsyncEventHandler
from wyoming.tts import (
    Synthesize,
    SynthesizeChunk,
    SynthesizeStart,
    SynthesizeStop,
    SynthesizeStopped
)

from utils import resolve_voice_name
from const import DEFAULT_VOICE

_LOGGER = logging.getLogger(__name__)

class PocketTTSEventHandler(AsyncEventHandler):
    def __init__(self, wyoming_info, synthesizer, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.wyoming_info_event = wyoming_info.event()
        self._is_streaming: Optional[bool] = None
        self._synthesize: Optional[Synthesize] = None
        self._sbd = SentenceBoundaryDetector()
        self._synthesizer = synthesizer

    def _get_timestamp(self):
        return int(time.time() * 1000)

    async def _synthesize_audio_chunks(self, text: str, voice_name: str) -> AsyncIterator[bytes]:
        chunk_queue: Queue[object] = Queue(maxsize=8)
        sentinel = object()
        errors: list[BaseException] = []
        stopped = threading.Event()

        def put_chunk(chunk: object) -> bool:
            while not stopped.is_set():
                try:
                    chunk_queue.put(chunk, timeout=0.1)
                    return True
                except Full:
                    pass
            return False

        def get_chunk() -> object:
            while not stopped.is_set():
                try:
                    return chunk_queue.get(timeout=0.1)
                except Empty:
                    pass
            return sentinel

        def worker() -> None:
            try:
                with closing(self._synthesizer.synthesize(text, voice_name)) as chunks:
                    while not stopped.is_set():
                        try:
                            chunk = next(chunks)
                        except StopIteration:
                            break
                        if not put_chunk(chunk):
                            break
            except BaseException as err:
                errors.append(err)
            finally:
                put_chunk(sentinel)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        try:
            while True:
                chunk = await asyncio.to_thread(get_chunk)
                if chunk is sentinel:
                    break
                yield chunk
        finally:
            stopped.set()
            await asyncio.to_thread(thread.join)

        if errors:
            raise errors[0]

    async def handle_event(self, event: object) -> bool:
        try:
            if Describe.is_type(event.type):
                await self.write_event(self.wyoming_info_event)
                _LOGGER.debug("Sent info")
                return True

            if Synthesize.is_type(event.type):
                if self._is_streaming:
                    # Ignore since this is only sent for compatibility reasons.
                    # For streaming, we expect:
                    # [synthesize-start] -> [synthesize-chunk]+ -> [synthesize]? -> [synthesize-stop]
                    return True

                # Sent outside a stream, so we must process it
                synthesize = Synthesize.from_event(event)
                self._synthesize = Synthesize(text="", voice=synthesize.voice)
                self._sbd = SentenceBoundaryDetector()
                start_sent = False
                for i, sentence in enumerate(self._sbd.add_chunk(synthesize.text)):
                    self._synthesize.text = sentence
                    await self._handle_synthesize(self._synthesize, send_start=(i == 0), send_stop=False)
                    start_sent = True

                self._synthesize.text = self._sbd.finish()
                if self._synthesize.text:
                    # Last sentence
                    await self._handle_synthesize(self._synthesize, send_start=(not start_sent), send_stop=True)
                else:
                    # No final sentence
                    if start_sent:
                        await self._send_audio_stop()
                    else:
                        await self.write_event(AudioStop().event())

                return True

            if SynthesizeStart.is_type(event.type):
                # Start of a stream
                stream_start = SynthesizeStart.from_event(event)
                self._is_streaming = True
                self._sbd = SentenceBoundaryDetector()
                self._synthesize = Synthesize(text="", voice=stream_start.voice)
                return True

            if SynthesizeChunk.is_type(event.type):
                assert self._synthesize is not None
                stream_chunk = SynthesizeChunk.from_event(event)
                for sentence in self._sbd.add_chunk(stream_chunk.text):
                    _LOGGER.debug("Synthesizing stream sentence: %s", sentence)
                    self._synthesize.text = sentence
                    await self._handle_synthesize(self._synthesize)

                return True

            if SynthesizeStop.is_type(event.type):
                assert self._synthesize is not None
                self._synthesize.text = self._sbd.finish()
                if self._synthesize.text:
                    # Final audio chunk(s)
                    await self._handle_synthesize(self._synthesize, send_start=True, send_stop=True)

                await self.write_event(SynthesizeStopped().event())
                self._is_streaming = False
                return True

            if not Synthesize.is_type(event.type):
                return True

            synthesize = Synthesize.from_event(event)
            return await self._handle_synthesize(synthesize)
        except (ConnectionResetError, BrokenPipeError):
            _LOGGER.debug("Client disconnected while writing Wyoming events")
            return False
        except Exception as err:
            try:
                await self.write_event(Error(text=str(err), code=err.__class__.__name__).event())
            except (ConnectionResetError, BrokenPipeError):
                _LOGGER.debug("Client disconnected before error event could be sent")
                return False
            raise err
    
    async def _handle_synthesize(self, synthesize: Synthesize, send_start: bool = True, send_stop: bool = True) -> None:
        text = emoji.replace_emoji(synthesize.text, replace="")
        voice_name = resolve_voice_name(synthesize, DEFAULT_VOICE)
        _LOGGER.debug("Synthesizing text len=%s with voice=%s", len(text), voice_name)
        # Keep draining audio while another worker holds the model lock.
        model = await asyncio.to_thread(self._synthesizer.get_model, voice_name)
        sample_rate = model.sample_rate

        if send_start:
            await self.write_event(AudioStart(sample_rate, 2, 1, self._get_timestamp()).event())

        if text.strip():
            async with aclosing(self._synthesize_audio_chunks(text.strip(), voice_name)) as chunks:
                async for chunk in chunks:
                    await self.write_event(AudioChunk(sample_rate, 2, 1, bytes(chunk), self._get_timestamp()).event())

        if send_stop:
            await self._send_audio_stop(sample_rate)

    async def _send_audio_stop(self, sample_rate: Optional[int] = None) -> None:
        if sample_rate is None:
            voice_name = resolve_voice_name(self._synthesize, DEFAULT_VOICE) if self._synthesize else DEFAULT_VOICE
            model = await asyncio.to_thread(self._synthesizer.get_model, voice_name)
            sample_rate = model.sample_rate

        # Give playback devices a little extra time to render the last sound.
        silence = bytes(int(sample_rate * 0.3) * 2)
        await self.write_event(AudioChunk(sample_rate, 2, 1, silence, self._get_timestamp()).event())
        await self.write_event(AudioStop(self._get_timestamp()).event())
