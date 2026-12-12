"""Sequential monochrome animation import and playback, independent of hardware."""
from dataclasses import dataclass
from pathlib import Path
from PIL import Image, ImageOps, ImageSequence

WIDTH, HEIGHT = 128, 64
MAX_FRAMES = 240
MAX_PIXELS = 4_000_000

@dataclass(frozen=True)
class Frame:
    bitmap: bytes
    duration_ms: int

def convert(image, duration=125):
    if image.width * image.height > MAX_PIXELS:
        raise ValueError("Image too large")
    rgba = image.convert("RGBA")
    bg = Image.new("RGBA", rgba.size, "black")
    bg.alpha_composite(rgba)
    gray = ImageOps.contain(bg.convert("L"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    canvas = Image.new("L", (WIDTH, HEIGHT))
    canvas.paste(gray, ((WIDTH-gray.width)//2, (HEIGHT-gray.height)//2))
    bitmap = canvas.point(lambda p: 255 if p >= 128 else 0, mode="1").tobytes()
    return Frame(bitmap, max(40, min(10000, int(duration))))

def import_animation(path):
    frames = []
    with Image.open(Path(path)) as im:
        if im.format not in ("PNG", "GIF"):
            raise ValueError("Only PNG and GIF supported")
        if im.width * im.height > MAX_PIXELS or getattr(im, "n_frames", 1) > MAX_FRAMES:
            raise ValueError("Animation exceeds limits")
        for frame in ImageSequence.Iterator(im):
            frames.append(convert(frame, frame.info.get("duration", 125)))
    return tuple(frames)

def import_sheet(path, rows, columns, duration=125):
    if not 1 <= rows*columns <= MAX_FRAMES or rows < 1 or columns < 1:
        raise ValueError("Invalid grid")
    with Image.open(Path(path)) as im:
        if im.format != "PNG" or im.width*im.height > MAX_PIXELS:
            raise ValueError("Invalid sheet")
        if im.width % columns or im.height % rows:
            raise ValueError("Grid must divide image evenly")
        w,h = im.width//columns,im.height//rows
        return tuple(convert(im.crop((x*w,y*h,(x+1)*w,(y+1)*h)),duration)
                     for y in range(rows) for x in range(columns))

def frame_at(frames, elapsed_ms):
    if not frames:
        raise ValueError("Empty animation")
    position = max(0, elapsed_ms) % sum(f.duration_ms for f in frames)
    for frame in frames:
        if position < frame.duration_ms:
            return frame
        position -= frame.duration_ms
    return frames[-1]

def choose_animation(*, alert=False, speaking=False, listening=False, thinking=False, music=False, idle="idle"):
    for active, name in ((alert,"alert"),(speaking,"talk"),(listening,"listen"),(thinking,"think"),(music,"dance")):
        if active:
            return name
    return idle
