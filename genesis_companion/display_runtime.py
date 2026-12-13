"""Native 128x64 rendering, without any GPIO, bus or service ownership."""
from dataclasses import dataclass
from threading import RLock
from time import monotonic
from math import isfinite
from PIL import Image, ImageDraw, ImageOps
from animation import frame_at
import packs

SIZE=(128,64)
BLANK=bytes(1024)

def text_frame(lines):
    img=Image.new("1",SIZE)
    draw=ImageDraw.Draw(img)
    for i,line in enumerate(lines[:5]):
        draw.text((2,2+i*12),str(line)[:21],fill=1)
    return img.tobytes()

def telemetry_lines(telemetry):
    def number(key,suffix):
        v=telemetry.get(key)
        return f"{v:.0f}{suffix}" if type(v) in (int,float) and isfinite(v) else "--"
    return ["CPU "+number("cpu_temp_c"," C"),"RAM "+number("ram_percent","%"),"Disk "+number("disk_percent","%")]

@dataclass(frozen=True)
class Render:
    intent: str
    bitmap: bytes | None
    state: str
    pack_id: str | None
    reason: str

class Renderer:
    def __init__(self,clock=monotonic):
        self.clock=clock
        self.lock=RLock()
        self.key=None
        self.started=0.0
        self.frames=()

    def render(self,settings,state,fetch_pack,telemetry=None,custom_pack=None,mouth=None,dance_phase=None):
        telemetry=telemetry or {}
        mode=settings["mode"]
        event=state["state"]
        with self.lock:
            if mode=="original":
                self.key=None
                return Render("release",None,event,None,"Original Pironman owner")
            if mode=="off":
                self.key=None
                return Render("blank",BLANK,event,None,"Display off requested")
            pack_id=state.get("pack_id")
            if mode=="custom" and event!="alert":
                pack_id=custom_pack
            if not pack_id:
                self.key=None
                # Missing character art is never replaced with another character.
                if event=="alert":
                    return Render("frame",text_frame(["SYSTEM WARNING",*telemetry_lines(telemetry)]),event,None,"Alert text fallback")
                if mode=="hybrid":
                    return Render("frame",text_frame(["GENESIS",*telemetry_lines(telemetry)]),event,None,"Telemetry only; animation missing")
                return Render("frame",text_frame(["GENESIS",event.upper(),"Animation unavailable"]),event,None,"Animation not available")
            now=self.clock()
            # Decode only on animation change, or explicit cache invalidation.
            key=(mode,settings["character"],event,pack_id)
            if self.key!=key:
                self.key=None
                try:
                    pack=fetch_pack(pack_id)
                    if mode!="custom" or event=="alert":
                        if pack["character"]!=settings["character"]:
                            raise ValueError("Character mismatch")
                    self.frames=packs.to_frames(pack)
                except (OSError,ValueError,TypeError,KeyError,RecursionError):
                    if event=="alert":
                        return Render("frame",text_frame(["SYSTEM WARNING",*telemetry_lines(telemetry)]),event,None,"Alert text fallback")
                    return Render("frame",text_frame(["GENESIS",event.upper(),"Animation unavailable"]),event,None,"Invalid or unavailable pack")
                self.key=key
                self.started=now
            frame=frame_at(self.frames,int((now-self.started)*1000))
            if event=="dance" and mode!="custom" and dance_phase is not None:
                duration=sum(f.duration_ms for f in self.frames)
                frame=frame_at(self.frames,int((dance_phase%1.0)*duration))
            # Optional reviewed talk pack convention: 3 frames ordered closed,
            # half-open, open. Other talk packs keep their original timing.
            if event=="talk" and mode!="custom" and mouth is not None and len(self.frames)==3:
                frame=self.frames[0 if mouth<0.15 else 1 if mouth<0.5 else 2]
            bitmap=frame.bitmap
            if mode=="hybrid":
                img=Image.frombytes("1",SIZE,bitmap)
                small=ImageOps.contain(img,(64,64),Image.Resampling.NEAREST)
                canvas=Image.new("1",SIZE)
                canvas.paste(small,((64-small.width)//2,(64-small.height)//2))
                draw=ImageDraw.Draw(canvas)
                draw.line((64,0,64,63),fill=1)
                for i,line in enumerate(telemetry_lines(telemetry)):
                    draw.text((67,6+i*16),line,fill=1)
                bitmap=canvas.tobytes()
            return Render("frame",bitmap,event,pack_id,"Native software rendering")

    def invalidate(self):
        with self.lock:
            self.key=None
