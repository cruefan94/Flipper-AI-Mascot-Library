"""Read-only acceptance checks for individual review packs, not artwork approval."""
import argparse
import hashlib
import json
from pathlib import Path
from animation import import_animation, frame_at
from display_runtime import Renderer, BLANK
import packs

def require(ok, message):
    if not ok:
        raise ValueError(message)

def face_motion(frames, box):
    """Require all changed pixels to stay within a reviewer-specified face rectangle.
    Coordinates are native pixels, right/bottom exclusive. Not a visual quality score.
    """
    x0,y0,x1,y1=box
    require(0<=x0<x1<=128 and 0<=y0<y1<=64,"Invalid face rectangle")
    mask=int.from_bytes(frames[0].bitmap,"big")
    counts=[]
    for frame in frames[1:]:
        delta=mask ^ int.from_bytes(frame.bitmap,"big")
        counts.append(delta.bit_count())
        while delta:
            bit=delta.bit_length()-1
            y,x=divmod(8191-bit,128)
            require(x0<=x<x1 and y0<=y<y1,
                    f"Motion outside face rectangle at ({x},{y})")
            delta ^= 1<<bit
    return {"face_box":list(box),"changed_pixels_vs_first":counts}

def verify(path, state, gif=None, face_box=None):
    path=Path(path)
    pack=packs.read(path)
    frames=packs.to_frames(pack)
    require(pack["character"]!="custom","Expected named companion")
    require(all(f.bitmap!=BLANK for f in frames),"Blank frame")
    distinct=len({f.bitmap for f in frames})
    require(distinct>=2,"No visible frame changes")
    if state=="talk":
        require(len(frames)==3 and distinct==3,"Speech requires three distinct mouth cels")
    motion=face_motion(frames,face_box) if face_box is not None else {}
    if gif is not None:
        require(import_animation(gif)==frames,"GIF pixels or durations differ from pack")
    now=[0.0]
    renderer=Renderer(lambda:now[0])
    settings={"mode":"companion","character":pack["character"]}
    snapshot={"state":state,"pack_id":pack["id"]}
    def render(**kw):
        out=renderer.render(settings,snapshot,lambda _:pack,**kw)
        require(out.intent=="frame" and out.pack_id==pack["id"],"Pack rendering failed")
        return out.bitmap
    require(render()==frames[0].bitmap,"First frame mismatch")
    elapsed=0
    for f in frames:
        now[0]=(elapsed+1)/1000
        require(render()==f.bitmap,"Timed frame mismatch")
        elapsed+=f.duration_ms
    now[0]=(elapsed+1)/1000
    require(render()==frames[0].bitmap,"Loop mismatch")
    if state=="talk":
        for amplitude,f in zip((0,.3,.8),frames):
            require(render(mouth=amplitude)==f.bitmap,"Mouth selection mismatch")
    if state=="dance":
        for phase in (0,.25,.5,.75):
            require(render(dance_phase=phase)==frame_at(frames,int(phase*elapsed)).bitmap,"Beat phase mismatch")
    warning=renderer.render(settings,{"state":"alert","pack_id":None},lambda _:pack)
    require(warning.reason=="Alert text fallback","Warning fallback mismatch")
    require(renderer.render(dict(settings,mode="original"),snapshot,lambda _:pack).intent=="release","Original release mismatch")
    return {"scope":"software checks only; visual approval and hardware testing excluded",
            "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"id":pack["id"],
            "character":pack["character"],"state":state,"frames":len(frames),
            "distinct_frames":distinct,"duration_ms":elapsed,"gif_verified":gif is not None,
            **motion,"timed_playback":"passed","warning_fallback":"passed","original_release":"passed"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pack",type=Path)
    p.add_argument("--state",required=True,choices=("idle","listen","think","talk","dance","happy","sad","sleep","wave"))
    p.add_argument("--gif",type=Path)
    p.add_argument("--face-box",nargs=4,type=int,metavar=("LEFT","TOP","RIGHT","BOTTOM"))
    a=p.parse_args()
    print(json.dumps(verify(a.pack,a.state,a.gif,a.face_box),indent=2))
