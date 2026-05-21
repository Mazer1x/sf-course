"""Speech-to-text proxy via Yandex SpeechKit."""

import asyncio
import tempfile
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, UploadFile

from src.config import settings

router = APIRouter(prefix="/speech", tags=["speech"])

YANDEX_STT_URL = "https://stt.api.cloud.yandex.net/speech/v1/stt:recognize"


async def _convert_to_pcm(input_data: bytes, input_ext: str) -> bytes:
    """Convert non-PCM audio to raw 16-bit PCM mono 16kHz via ffmpeg."""
    with tempfile.NamedTemporaryFile(suffix=input_ext, delete=False) as inf:
        inf.write(input_data)
        in_path = Path(inf.name)

    out_path = in_path.with_suffix(".raw")
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-y", "-i", str(in_path),
            "-f", "s16le", "-acodec", "pcm_s16le",
            "-ar", "16000", "-ac", "1",
            str(out_path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=10)
        if proc.returncode != 0:
            print(f"[SPEECH] ffmpeg failed: {stderr.decode()[-300:]}")
            raise HTTPException(status_code=500, detail="Audio conversion failed")

        return out_path.read_bytes()
    finally:
        in_path.unlink(missing_ok=True)
        out_path.unlink(missing_ok=True)


@router.post("/recognize", summary="Speech-to-text via Yandex SpeechKit")
async def recognize(audio: UploadFile) -> dict:
    """Accept audio from the browser and proxy to Yandex SpeechKit."""
    api_key = settings.YANDEX_SPEECHKIT_API_KEY
    if not api_key:
        raise HTTPException(status_code=503, detail="SpeechKit not configured")

    raw = await audio.read()
    content_type = audio.content_type or ""
    filename = audio.filename or ""
    print(f"[SPEECH] type={content_type} file={filename} size={len(raw)} B")

    if len(raw) > 2_097_152:
        raise HTTPException(status_code=413, detail="Audio too large (max 2MB)")
    if len(raw) < 100:
        raise HTTPException(status_code=400, detail="Audio too short")

    is_raw_pcm = "pcm" in content_type or filename.endswith(".pcm")

    if is_raw_pcm:
        pcm_data = raw
        print(f"[SPEECH] Raw PCM, no conversion needed ({len(pcm_data)} B)")
    else:
        ext = ".webm" if "webm" in content_type else ".ogg" if "ogg" in content_type else ".webm"
        pcm_data = await _convert_to_pcm(raw, ext)
        print(f"[SPEECH] Converted {ext} -> PCM ({len(pcm_data)} B)")

    duration = len(pcm_data) / (16000 * 2)
    print(f"[SPEECH] Duration: {duration:.1f}s, sending to Yandex (lpcm 16kHz)")

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            resp = await client.post(
                YANDEX_STT_URL,
                params={
                    "lang": "ru-RU",
                    "format": "lpcm",
                    "sampleRateHertz": 16000,
                },
                headers={"Authorization": f"Api-Key {api_key}"},
                content=pcm_data,
            )
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail="SpeechKit timeout")

    print(f"[SPEECH] Yandex: {resp.status_code} {resp.text[:300]}")

    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="SpeechKit recognition failed")

    body = resp.json()
    text = body.get("result", "")
    print(f"[SPEECH] Result: '{text}'")
    return {"text": text}
