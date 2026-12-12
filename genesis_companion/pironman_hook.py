"""Only the existing Pironman display routine may call image_or_original.
No GPIO, I2C, fan, RGB, service or power-management changes.
"""
import atexit
from threading import Lock
from time import monotonic, sleep
from PIL import Image
from genesis_display_bridge import FrameWorker, Output
try:
    from genesis_display_refresh import IdleRefresh
except ImportError:
    IdleRefresh=None

_refresh=IdleRefresh() if IdleRefresh is not None else None

_worker=None
_lock=Lock()

def close():
    global _worker
    with _lock:
        worker,_worker=_worker,None
    if worker is not None:
        worker.stop()

atexit.register(close)

def image_or_original(original):
    global _worker
    try:
        if original.mode!="1" or original.size!=(128,64):
            return original
        with _lock:
            if _worker is None:
                worker=FrameWorker()
                worker.start()
                _worker=worker
            output=_worker.cache.read()
        if output.intent=="release" or output.bitmap is None:
            if _refresh is not None:
                _refresh.reset()
            return original
        frame=Image.frombytes("1",(128,64),output.bitmap)
        if _refresh is not None:
            _refresh.last_bitmap=output.bitmap
            _refresh.last_write=monotonic()
        return frame
    except Exception:
        # Do not propagate optional companion failures into the vendor loop.
        return original


def idle_sleep(seconds,oled,original,allowed):
    """Same-thread refresh in the existing sleep window; no parallel OLED writes."""
    deadline=monotonic()+max(0,seconds)
    try:
        if _refresh is not None and not _refresh.disabled and _worker is not None:
            def draw(frame):
                oled.image(frame)
                oled.display()
            _refresh.run(max(0,deadline-monotonic()),_worker.cache.read,draw,allowed,original)
    except Exception:
        if _refresh is not None:
            _refresh.disabled=True
    finally:
        rest=deadline-monotonic()
        if rest>0:
            sleep(rest)
