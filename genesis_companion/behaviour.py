"""Companion state and animation routing, independent of display and audio drivers."""
from dataclasses import dataclass
from math import isfinite
from threading import RLock
from time import monotonic

STATES=("idle","listen","think","talk","dance","happy","sad","sleep","alert","wave")
CHARACTERS=("01","02","05","06","09","11","12","14")
EVENTS={"listen": "listen","think":"think","talk":"talk","music":"dance",
        "success":"happy","failure":"sad","sleep":"sleep","warning":"alert","greet":"wave"}
PRIORITY=("warning","talk","listen","think","success","failure","greet","music","sleep")
BUILTIN_ROUTES={("01","dance"):"chibi-idol-dance"}

@dataclass(frozen=True)
class Event:
    expires: float

class Behaviour:
    def __init__(self,clock=monotonic):
        self.clock=clock
        self.events={}
        self.lock=RLock()

    def signal(self,name,seconds):
        if name not in EVENTS or type(seconds) not in (int,float) or not isfinite(seconds) or not 0<seconds<=300:
            raise ValueError("Invalid event or duration")
        with self.lock:
            self.events[name]=Event(self.clock()+seconds)

    def clear(self,name=None):
        with self.lock:
            if name is None:
                self.events.clear()
            elif name in EVENTS:
                self.events.pop(name,None)
            else:
                raise ValueError("Invalid event")

    def snapshot(self,settings,catalog,routes=None):
        with self.lock:
            now=self.clock()
            self.events={k:v for k,v in self.events.items() if v.expires>now}
            active=set(self.events)
        character=settings["character"]
        mode=settings["mode"]
        manual=settings["animation"]
        # Safety is independent of entertainment settings; this is not a hardware safety controller.
        if "warning" in active:
            state="alert"
        elif manual!="automatic":
            state=manual
        else:
            state="idle"
            for event in PRIORITY:
                if event=="music" and not settings["music"]:
                    continue
                if event in active:
                    state=EVENTS[event]
                    break
        if mode=="music" and state=="idle" and settings["music"] and "music" in active:
            state="dance"
        mapping=BUILTIN_ROUTES.copy()
        if routes:
            mapping.update(routes)
        available={p["id"]:p for p in catalog if p["character"]==character}
        pack_id=mapping.get((character,state))
        if pack_id not in available:
            pack_id=None
        # A missing expression must not display another character, or a cheerful
        # dance during an alert. No silent substitution of unapproved artwork.
        return {"character":character,"mode":mode,"state":state,"pack_id":pack_id,
                "active_events":sorted(active),"hardware_output":False,
                "display_enabled":mode not in ("original","off"),
                "artwork_missing":pack_id is None}
