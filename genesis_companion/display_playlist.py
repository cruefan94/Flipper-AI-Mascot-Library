"""Ordered, repeatable display playlists. No physical device access."""
import json
from time import monotonic
from threading import RLock
import packs

KINDS=("original","telemetry","cpu","memory","disk","animation","hybrid","companion","music","blank")
PACK_KINDS=("animation","hybrid")
MAX_ITEMS=32
DEFAULT=[{"kind":"original","seconds":10,"pack_id":None}]

def validate(items):
    if not isinstance(items,list) or not 1<=len(items)<=MAX_ITEMS:
        raise ValueError("Choose 1 to 32 screens")
    for item in items:
        if not isinstance(item,dict) or set(item)!={"kind","seconds","pack_id"}:
            raise ValueError("Invalid screen")
        if item["kind"] not in KINDS or type(item["seconds"]) is not int or not 1<=item["seconds"]<=300:
            raise ValueError("Invalid screen or duration")
        key=item["pack_id"]
        if item["kind"] in PACK_KINDS:
            if not isinstance(key,str) or not packs.ID.fullmatch(key):
                raise ValueError("Choose an animation pack")
        elif key is not None:
            raise ValueError("This screen does not take a pack")
    return items

class Rotation:
    def __init__(self,clock=monotonic):
        self.clock=clock
        self.lock=RLock()
        self.key=None
        self.start=0
        self.last=None
        self.index=None
        self.was_paused=False

    def reset(self):
        with self.lock:
            self.key=None
            self.last=None
            self.index=None

    def current(self,items,paused=False):
        validate(items)
        key=json.dumps(items,sort_keys=True)
        with self.lock:
            now=self.clock()
            if key!=self.key:
                self.key=key
                self.start=now
                self.last=now
                self.index=None
                self.was_paused=False
            elif paused or self.was_paused:
                self.start+=max(0,now-self.last)
            self.last=now
            self.was_paused=paused
            elapsed=max(0,now-self.start)%sum(i["seconds"] for i in items)
            for index,item in enumerate(items):
                if elapsed<item["seconds"]:
                    changed=index!=self.index
                    self.index=index
                    return index,item,item["seconds"]-elapsed,changed
                elapsed-=item["seconds"]
            raise RuntimeError("Invalid playlist timing")

    def step(self,items,direction):
        """Move one slot forward/back; restart that slot's dwell interval."""
        if type(direction) is not int or direction not in (-1,1):
            raise ValueError("Invalid direction")
        with self.lock:
            index,_,_,_=self.current(items)
            target=(index+direction)%len(items)
            now=self.clock()
            self.start=now-sum(i["seconds"] for i in items[:target])
            self.last=now
            self.index=None
            self.was_paused=False
            return target
