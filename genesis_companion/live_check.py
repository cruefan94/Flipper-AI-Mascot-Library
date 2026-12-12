"""Opt-in real-runtime acceptance checks, not a substitute for physical tests."""
import argparse
import io
import json
import time
import wave
from pathlib import Path
import conversation
import speech

def check(character,ai=False,voice=False,wav=None):
    results={"character":character,"ai":{"status":"not_run"},"voice":{"status":"not_run"},
             "recognition":{"status":"not_run"},"physical_oled":{"status":"not_run"}}
    if ai:
        start=time.monotonic()
        try:
            text=conversation.complete(character,"Reply with a short greeting for a local system test.")
            results["ai"]={"status":"passed","seconds":round(time.monotonic()-start,2),"reply_chars":len(text)}
        except (conversation.ConversationError,ValueError,TypeError):
            results["ai"]={"status":"failed","reason":"Local AI endpoint did not return a valid reply"}
    if voice:
        start=time.monotonic()
        try:
            data=speech.synthesize(character,"Genesis local voice test.")
            with wave.open(io.BytesIO(data),"rb") as w:
                duration=w.getnframes()/w.getframerate()
            results["voice"]={"status":"passed","seconds":round(time.monotonic()-start,2),"audio_seconds":round(duration,2),"playback_tested":False}
        except (speech.SpeechError,ValueError,OSError,wave.Error,ZeroDivisionError):
            results["voice"]={"status":"failed","reason":"Local voice generation failed"}
    if wav:
        start=time.monotonic()
        try:
            with Path(wav).open("rb") as f:
                raw=f.read(speech.MAX_WAV+1)
            text=speech.transcribe(raw)
            results["recognition"]={"status":"passed" if text else "no_speech_detected","seconds":round(time.monotonic()-start,2),"transcript_chars":len(text),"accuracy_reviewed":False}
        except (speech.SpeechError,ValueError,OSError):
            results["recognition"]={"status":"failed","reason":"Local transcription failed"}
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--character",default="01",choices=conversation.PROFILES)
    p.add_argument("--ai",action="store_true")
    p.add_argument("--voice",action="store_true")
    p.add_argument("--wav",help="Optional personal mono 16 kHz PCM WAV, max 25 seconds")
    args=p.parse_args()
    if not (args.ai or args.voice or args.wav):
        p.error("Select at least one explicit live test")
    result=check(args.character,args.ai,args.voice,args.wav)
    print(json.dumps(result,indent=2))
    if any(x.get("status") in ("failed","no_speech_detected") for x in result.values() if isinstance(x,dict)):
        raise SystemExit(1)
if __name__=="__main__":main()
