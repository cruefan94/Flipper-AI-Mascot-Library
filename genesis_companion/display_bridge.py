"""Integration contract for the existing OLED owner; not installed into Pironman.
No direct driver access. Invoke only from a verified owner's display loop.
"""
import base64
import binascii
import http.client
import json
from dataclasses import dataclass

@dataclass(frozen=True)
class Output:
    intent:str
    bitmap:bytes|None
    fps:int

def decode(data):
    if not isinstance(data,dict) or data.get("physical_output") is not False:
        raise ValueError("Invalid renderer protocol")
    intent=data.get("intent")
    fps=data.get("fps")
    if intent not in ("release","blank","frame") or type(fps) is not int or not 1<=fps<=15:
        raise ValueError("Invalid renderer intent")
    if intent=="release":
        if data.get("bitmap") is not None:
            raise ValueError("Release must not carry bitmap")
        return Output(intent,None,fps)
    raw=data.get("bitmap")
    if not isinstance(raw,str) or len(raw)!=1368:
        raise ValueError("Invalid bitmap")
    try:
        bitmap=base64.b64decode(raw,validate=True)
    except (TypeError,binascii.Error) as exc:
        raise ValueError("Invalid bitmap") from exc
    if len(bitmap)!=1024 or (intent=="blank" and any(bitmap)):
        raise ValueError("Invalid native frame")
    return Output(intent,bitmap,fps)

def fetch(port=8765,timeout=0.2):
    # No remote URLs or redirects, and a bounded response.
    connection=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
    try:
        connection.request("GET","/api/display/frame",headers={"Host":"127.0.0.1:8765"})
        response=connection.getresponse()
        if response.status!=200:
            raise ValueError("Renderer not ready")
        body=response.read(8193)
        if len(body)>8192:
            raise ValueError("Oversized renderer response")
        return decode(json.loads(body))
    finally:
        connection.close()

def owner_tick(draw_original,draw_bitmap,read=fetch):
    """A single cooperative display iteration, never a second bus writer.
    Callbacks are supplied by the original verified OLED owner.
    The original display is used on missing/unavailable/invalid output.
    Do not install without identifying the actual owner and reviewing its loop.
    """
    try:
        output=read()
        if output.intent not in ("release","frame","blank"):
            raise ValueError("Invalid renderer intent")
    except (OSError,ValueError,TypeError,AttributeError,http.client.HTTPException,RecursionError):
        draw_original()
        return "fallback",4
    if output.intent=="release":
        draw_original()
        return "original",output.fps
    try:
        draw_bitmap(output.bitmap)
        return "companion",output.fps
    except (OSError,ValueError,TypeError):
        draw_original()
        return "fallback",4
