"""Artwork coverage and review-only preview export, never commits or installs art."""
import argparse
import json
from pathlib import Path
from PIL import Image
import packs
from behaviour import CHARACTERS,BUILTIN_ROUTES,STATES
from animation import import_animation,import_sheet

# Production inventory; listed concepts are not claims of existing artwork.
EMOTIONS=("neutral","happy","sad","angry","shy","embarrassed","excited","surprised",
          "worried","sleepy","playful","thoughtful","confused","proud","relieved",
          "curious","calm","focused","disappointed","determined","amused","grateful")
ANIMATION_TARGETS=tuple(STATES)+(
    "blink","breathing","stretch","hair-sway","nod","wink","smile","laugh","cry","angry",
    "shy","embarrassed","excited","surprised","worried","playful","confused","proud","relieved",
    "curious","calm","focused","disappointed","determined","amused","grateful",
    "dance-slow","dance-upbeat","dance-rock","dance-freestyle","dance-sway","yawn","greeting")
CORE=tuple(STATES)

def coverage(catalog,routes):
    """Only valid installed packs count; built-in approval is distinct from custom imports."""
    mapping=dict(BUILTIN_ROUTES)
    mapping.update(routes)
    by_id={p["id"]:p for p in catalog}
    results=[]
    for char in CHARACTERS:
        installed=[]
        builtin=[]
        missing=[]
        for state in CORE:
            item=by_id.get(mapping.get((char,state)))
            if not item or item["character"]!=char:
                missing.append(state)
            else:
                installed.append(state)
                if item.get("builtin") is True:
                    builtin.append(state)
        results.append({"character":char,"mapped_states":installed,"builtin_states":builtin,"missing_states":missing,
                        "library_packs":sum(p["character"]==char for p in catalog)})
    return {"characters":results,"core_slots":len(CHARACTERS)*len(CORE),
            "mapped_core_slots":sum(len(x["mapped_states"]) for x in results),
            "builtin_core_slots":sum(len(x["builtin_states"]) for x in results),
            "emotion_target":len(EMOTIONS),"animation_target":len(ANIMATION_TARGETS),
            "note":"Mapped states may reuse packs; counts are not distinct animation or emotion completion."}

def prepare_preview(source,dest,character,pack_id,title,rows=1,columns=1):
    if character not in CHARACTERS:
        raise ValueError("Choose an approved companion ID")
    if rows*columns>1:
        frames=import_sheet(source,rows,columns)
    else:
        frames=import_animation(source)
    pack=packs.from_frames(pack_id,title,character,frames)
    dest=Path(dest)
    dest.mkdir(mode=0o700,exist_ok=False)
    (dest/"candidate.json").write_text(json.dumps(pack,separators=(",",":")))
    images=[Image.frombytes("1",(128,64),f.bitmap).convert("L").resize((512,256),Image.Resampling.NEAREST) for f in frames]
    images[0].save(dest/"review.gif",save_all=True,append_images=images[1:],duration=[f.duration_ms for f in frames],loop=0,optimize=False)
    (dest/"review.json").write_text(json.dumps({"character":character,"id":pack_id,"frames":len(frames),
        "unique_frames":len({f.bitmap for f in frames}),"approval":"pending owner review","installed":False},indent=2))
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source")
    p.add_argument("output")
    p.add_argument("--character",required=True,choices=CHARACTERS)
    p.add_argument("--id",required=True)
    p.add_argument("--title",required=True)
    p.add_argument("--rows",type=int,default=1)
    p.add_argument("--columns",type=int,default=1)
    a=p.parse_args()
    if min(a.rows,a.columns)<1:
        p.error("Rows and columns must be positive")
    print(prepare_preview(a.source,a.output,a.character,a.id,a.title,a.rows,a.columns))
    print("Review-only candidate; no artwork installed or approved.")

if __name__=="__main__":main()
