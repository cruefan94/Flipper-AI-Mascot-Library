"""Versioned animation packs: plain JSON, no executable content or archive extraction."""
import base64
import binascii
import json
import re
import tempfile
from pathlib import Path
from animation import Frame, MAX_FRAMES

MAX_PACK_BYTES = 400_000
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}", re.ASCII)

def validate(pack):
    if type(pack) is not dict or set(pack) != {"schema","id","title","character","frames"}:
        raise ValueError("Invalid pack fields")
    if type(pack["schema"]) is not int or pack["schema"] != 1:
        raise ValueError("Unsupported pack version")
    if not isinstance(pack["id"],str) or not ID.fullmatch(pack["id"]):
        raise ValueError("Invalid pack ID")
    if not isinstance(pack["title"],str) or not 1 <= len(pack["title"]) <= 80:
        raise ValueError("Invalid title")
    if pack["character"] not in ("01","02","05","06","09","11","12","14","custom"):
        raise ValueError("Invalid character")
    frames = pack["frames"]
    if type(frames) is not list or not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError("Invalid frame count")
    for item in frames:
        if type(item) is not dict or set(item) != {"bitmap","duration_ms"}:
            raise ValueError("Invalid frame fields")
        duration = item["duration_ms"]
        if type(duration) is not int or not 40 <= duration <= 10000:
            raise ValueError("Invalid frame timing")
        try:
            if not isinstance(item["bitmap"],str) or len(item["bitmap"]) != 1368:
                raise ValueError("Invalid bitmap length")
            raw = base64.b64decode(item["bitmap"],validate=True)
            if len(raw) != 1024:
                raise ValueError("Invalid bitmap size")
        except (binascii.Error, TypeError) as exc:
            raise ValueError("Invalid bitmap") from exc
    return pack

def from_frames(pack_id,title,character,frames):
    return validate({"schema":1,"id":pack_id,"title":title,"character":character,
        "frames":[{"bitmap":base64.b64encode(f.bitmap).decode("ascii"),"duration_ms":f.duration_ms} for f in frames]})

def to_frames(pack):
    return tuple(Frame(base64.b64decode(f["bitmap"]),f["duration_ms"]) for f in validate(pack)["frames"])

def parse(data):
    if len(data)>MAX_PACK_BYTES:
        raise ValueError("Pack too large")
    return validate(json.loads(data))

def read(path):
    with Path(path).open("rb") as f:
        return parse(f.read(MAX_PACK_BYTES+1))

def install(root,pack):
    validate(pack)
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    data=json.dumps(pack,ensure_ascii=True,separators=(",",":")).encode()
    if len(data)>MAX_PACK_BYTES:
        raise ValueError("Pack too large")
    dest=root/(pack["id"]+".json")
    # Atomic replacement, safe with simultaneous reads.
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
        temp=Path(f.name)
        try:
            f.write(data)
            f.flush()
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)
    return dest

def get(root,pack_id):
    if not isinstance(pack_id,str) or not ID.fullmatch(pack_id):
        raise ValueError("Invalid pack ID")
    pack=read(Path(root)/(pack_id+".json"))
    if pack["id"]!=pack_id:
        raise ValueError("Pack ID mismatch")
    return pack

def catalog(root):
    results=[]
    for path in sorted(Path(root).glob("*.json")):
        try:
            pack=get(root,path.stem)
            results.append({k:pack[k] for k in ("id","title","character")} | {"frame_count":len(pack["frames"])})
        except (ValueError,OSError,TypeError,RecursionError):
            continue
    return results
