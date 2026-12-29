"""One-time setup for local speech recognition used by float_voice.py.

Creates asr_env (venv) with faster-whisper and caches the small model under models/.
After this, recording -> transcription works fully offline.
"""
import subprocess, sys, venv
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV = HERE / "asr_env"
PY = ENV / "Scripts" / "python.exe"
MODELS = HERE / "models"
MODELS.mkdir(exist_ok=True)

ready = PY.exists() and subprocess.run(
    [str(PY), "-c", "import faster_whisper"], capture_output=True).returncode == 0
if not ready:
    if not PY.exists():
        print("creating venv ...", flush=True)
        venv.create(str(ENV), with_pip=True)
    print("installing faster-whisper ...", flush=True)
    subprocess.run([str(PY), "-m", "pip", "install", "faster-whisper"], check=True)
else:
    print("faster-whisper already present", flush=True)

print("warming up small model ...", flush=True)
subprocess.run([str(PY), "-X", "utf8", "-c",
                "from faster_whisper import WhisperModel;"
                "WhisperModel('small',device='cpu',compute_type='int8',"
                f"download_root=r'{MODELS}');print('asr ready')"], check=True)
print("done", flush=True)
