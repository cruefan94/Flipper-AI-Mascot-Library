"""Optional offline speech adapters. No automatic download, audio retention or cloud fallback."""
import io
import json
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from threading import Lock

CHARACTERS=("01","02","05","06","09","11","12","14")
MAX_WAV=1_000_000
MAX_SECONDS=25
MAX_OUTPUT=4_000_000
MODEL_LOCK=Lock()
_MODEL=None
_MODEL_PATH=None

class SpeechError(Exception):
    pass

def voice_path(character):
    if character not in CHARACTERS:
        raise ValueError("Invalid character")
    value=os.environ.get("GENESIS_VOICE_"+character) or os.environ.get("GENESIS_VOICE_DEFAULT")
    if not value:
        return None
    path=Path(value).expanduser()
    if path.suffix!=".onnx" or not path.is_file() or not Path(str(path)+".json").is_file():
        return None
    return path.resolve()

def capabilities(character):
    model=os.environ.get("GENESIS_VOSK_MODEL","")
    return {"voice_configured":voice_path(character) is not None,
            "recognition_configured":bool(model and Path(model).expanduser().is_dir())}

def synthesize(character,text):
    model=voice_path(character)
    if not model:
        raise SpeechError("Configure a local Piper voice for this character")
    if not isinstance(text,str) or not 1<=len(text)<=4000:
        raise ValueError("Invalid speech text")
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"reply.wav"
        try:
            subprocess.run([sys.executable,"-m","piper_tts","-m",str(model),"-f",str(path)],
                           input=text.encode("utf-8"),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           check=True,timeout=45)
            if path.stat().st_size>MAX_OUTPUT:
                raise SpeechError("Speech output too large")
            data=path.read_bytes()
            with wave.open(io.BytesIO(data),"rb") as w:
                if w.getnframes()<=0 or w.getframerate()<=0:
                    raise SpeechError("Empty speech output")
            return data
        except (OSError,subprocess.SubprocessError,wave.Error,EOFError) as exc:
            raise SpeechError("Offline voice generation failed") from exc

def decode_pcm(data):
    if not isinstance(data,bytes) or not 0<len(data)<=MAX_WAV:
        raise ValueError("Invalid audio size")
    try:
        with wave.open(io.BytesIO(data),"rb") as w:
            if w.getnchannels()!=1 or w.getsampwidth()!=2 or w.getframerate()!=16000 or w.getcomptype()!="NONE":
                raise ValueError("Expected 16 kHz mono 16-bit PCM WAV")
            n=w.getnframes()
            if not 1<=n<=16000*MAX_SECONDS:
                raise ValueError("Recording must be at most 25 seconds")
            pcm=w.readframes(n)
            if len(pcm)!=n*2:
                raise ValueError("Truncated audio")
            return pcm
    except (wave.Error,EOFError) as exc:
        raise ValueError("Invalid WAV") from exc

def transcribe(data):
    pcm=decode_pcm(data)
    configured=os.environ.get("GENESIS_VOSK_MODEL")
    if not configured or not Path(configured).expanduser().is_dir():
        raise SpeechError("Configure a local Vosk model first")
    path=str(Path(configured).expanduser().resolve())
    global _MODEL,_MODEL_PATH
    with MODEL_LOCK:
        try:
            from vosk import Model,KaldiRecognizer
            if _MODEL is None or _MODEL_PATH!=path:
                _MODEL=Model(model_path=path)
                _MODEL_PATH=path
            recognizer=KaldiRecognizer(_MODEL,16000)
            parts=[]
            for offset in range(0,len(pcm),8000):
                if recognizer.AcceptWaveform(pcm[offset:offset+8000]):
                    parts.append(json.loads(recognizer.Result()).get("text",""))
            parts.append(json.loads(recognizer.FinalResult()).get("text",""))
            return " ".join(p for p in parts if p).strip()[:1200]
        except (ImportError,RuntimeError,OSError,ValueError) as exc:
            raise SpeechError("Offline recognition unavailable") from exc
