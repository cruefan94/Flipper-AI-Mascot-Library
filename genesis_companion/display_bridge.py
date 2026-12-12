"""Integration contract for the existing OLED owner; not installed into Pironman.
No direct driver access. Invoke only from a verified owner's display loop.
"""
import base64
import binascii
import http.client
import json
from dataclasses import dataclass
from threading import Event, Lock, Thread
from time import monotonic
from math import isfinite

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


class FrameCache:
    """Non-blocking handoff for an existing display owner.
    A background reader may publish frames; the owner never performs HTTP.
    Expired/invalid data releases the display to its original routine.
    """
    def __init__(self,clock=monotonic,max_age=0.6):
        if type(max_age) not in (int,float) or not isfinite(max_age) or not 0.1<=max_age<=2:
            raise ValueError("Invalid maximum frame age")
        self.clock=clock
        self.max_age=max_age
        self.lock=Lock()
        self.value=None
        self.timestamp=0.0

    def publish(self,output):
        if not isinstance(output,Output):
            raise ValueError("Invalid frame")
        # Validate even when the reader is replaced by a test or local adapter.
        checked=decode({"intent":output.intent,"bitmap":base64.b64encode(output.bitmap).decode("ascii") if output.bitmap is not None else None,"fps":output.fps,"physical_output":False})
        with self.lock:
            self.value=checked
            self.timestamp=self.clock()

    def clear(self):
        with self.lock:
            self.value=None

    def read(self):
        with self.lock:
            age=self.clock()-self.timestamp
            if self.value is None or not 0<=age<self.max_age:
                return Output("release",None,4)
            return self.value


class FrameWorker:
    """Explicitly started, bounded polling worker; never writes OLED or GPIO."""
    def __init__(self,reader=fetch,cache=None):
        self.reader=reader
        self.cache=cache if cache is not None else FrameCache()
        self.stop_event=Event()
        self.lifecycle=Lock()
        self.thread=None

    def start(self):
        with self.lifecycle:
            if self.thread is not None and self.thread.is_alive():
                raise RuntimeError("Frame worker already running")
            self.cache.clear()
            self.stop_event.clear()
            self.thread=Thread(target=self._loop,name="genesis-frame-reader",daemon=True)
            self.thread.start()

    def _loop(self):
        try:
            while not self.stop_event.is_set():
                began=monotonic()
                delay=0.25
                try:
                    output=self.reader()
                    if self.stop_event.is_set():
                        break
                    self.cache.publish(output)
                    delay=min(0.25,self.cache.max_age/2,1/max(1,min(15,output.fps)))
                except (OSError,ValueError,TypeError,AttributeError,http.client.HTTPException,RecursionError):
                    self.cache.clear()
                self.stop_event.wait(max(0.01,delay-(monotonic()-began)))
        finally:
            self.cache.clear()

    def stop(self):
        with self.lifecycle:
            self.stop_event.set()
            self.cache.clear()
            if self.thread is not None:
                self.thread.join(timeout=1)
                if self.thread.is_alive():
                    return False
                self.thread=None
            self.cache.clear()
            return True

    def owner_tick(self,draw_original,draw_bitmap):
        read=(lambda:Output("release",None,4)) if self.stop_event.is_set() else self.cache.read
        return owner_tick(draw_original,draw_bitmap,read=read)
