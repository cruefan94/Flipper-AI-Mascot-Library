"""Only the existing Pironman display routine may call image_or_original.
No GPIO, I2C, fan, RGB, service or power-management changes.
"""
import atexit
from threading import Lock
from PIL import Image
from genesis_display_bridge import FrameWorker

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
            return original
        return Image.frombytes("1",(128,64),output.bitmap)
    except Exception:
        # Do not propagate optional companion failures into the vendor loop.
        return original
