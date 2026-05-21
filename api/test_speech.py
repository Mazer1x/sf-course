"""Test Yandex SpeechKit STT with generated audio."""
import os
import subprocess
import httpx

YANDEX_STT_URL = "https://stt.api.cloud.yandex.net/speech/v1/stt:recognize"
KEY = os.environ.get("YANDEX_SPEECHKIT_API_KEY", "")

print(f"Key: {KEY[:8]}..." if KEY else "NO KEY SET")

# Generate 3 seconds of speech-like audio (white noise simulating voice)
subprocess.run(
    ["ffmpeg", "-y", "-f", "lavfi", "-i",
     "anoisesrc=d=3:c=pink:r=16000:a=0.5",
     "-f", "s16le", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1",
     "/tmp/test_pcm.raw"],
    capture_output=True,
)
pcm = open("/tmp/test_pcm.raw", "rb").read()
print(f"PCM size: {len(pcm)} bytes")

# Test 1: lpcm format
print("\n--- STT with lpcm 16kHz ---")
r = httpx.post(
    YANDEX_STT_URL,
    params={"lang": "ru-RU", "format": "lpcm", "sampleRateHertz": 16000},
    headers={"Authorization": f"Api-Key {KEY}"},
    content=pcm,
    timeout=10,
)
print(f"Status: {r.status_code}")
print(f"Body: {r.text[:500]}")

# Test 2: oggopus format  
subprocess.run(
    ["ffmpeg", "-y", "-f", "lavfi", "-i",
     "anoisesrc=d=3:c=pink:r=48000:a=0.5",
     "-c:a", "libopus", "-b:a", "48k", "-ar", "48000", "-ac", "1",
     "/tmp/test_ogg.ogg"],
    capture_output=True,
)
ogg = open("/tmp/test_ogg.ogg", "rb").read()
print(f"\n--- STT with oggopus ---")
print(f"OGG size: {len(ogg)} bytes")
r2 = httpx.post(
    YANDEX_STT_URL,
    params={"lang": "ru-RU", "format": "oggopus"},
    headers={"Authorization": f"Api-Key {KEY}"},
    content=ogg,
    timeout=10,
)
print(f"Status: {r2.status_code}")
print(f"Body: {r2.text[:500]}")

# Test 3: check if key is valid at all by sending garbage
print("\n--- STT with garbage data ---")
r3 = httpx.post(
    YANDEX_STT_URL,
    params={"lang": "ru-RU", "format": "lpcm", "sampleRateHertz": 16000},
    headers={"Authorization": f"Api-Key INVALID_KEY"},
    content=pcm[:1000],
    timeout=10,
)
print(f"Status: {r3.status_code}")
print(f"Body: {r3.text[:500]}")
