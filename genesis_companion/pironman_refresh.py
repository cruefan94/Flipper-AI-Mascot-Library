"""Optional same-thread OLED refresh during the original Pironman sleep window.

No second hardware writer, bus configuration changes, or fan loop acceleration.
The factory loop always resumes at its original deadline unless a driver call
itself overruns. Physical I2C timing must be measured before activation.
"""
from time import monotonic, sleep
from PIL import Image

class IdleRefresh:
    def __init__(self,clock=monotonic,wait=sleep):
        self.clock=clock
        self.wait=wait
        self.write_budget=0.15
        self.last_bitmap=None
        self.last_write=None
        self.overruns=0
        self.disabled=False

    def run(self,seconds,read,draw,allowed,original=None):
        deadline=self.clock()+max(0,seconds)
        def remaining():
            return max(0,deadline-self.clock())
        try:
            while not self.disabled and remaining()>0:
                if not allowed():
                    break
                output=read()
                if output.intent=="release" or output.bitmap is None:
                    # Restore the normal image immediately if we previously
                    # displayed a companion and sufficient idle time remains.
                    if self.last_bitmap is not None and original is not None and remaining()>self.write_budget+0.025:
                        if not allowed():
                            break
                        began=self.clock()
                        draw(original)
                        self._observe(began,deadline)
                    self.last_bitmap=None
                    break
                period=1/max(1,min(15,output.fps))
                now=self.clock()
                if self.last_write is not None and now-self.last_write<period:
                    self.wait(min(remaining(),max(0.005,min(0.02,period-(now-self.last_write)))))
                    continue
                if output.bitmap==self.last_bitmap:
                    self.wait(min(remaining(),0.02))
                    continue
                if remaining()<=self.write_budget+0.025:
                    break
                if not allowed():
                    break
                frame=Image.frombytes("1",(128,64),output.bitmap)
                began=self.clock()
                draw(frame)
                self.last_bitmap=output.bitmap
                self.last_write=began
                self._observe(began,deadline)
        except Exception:
            # Optional animation failures must never escape into vendor main().
            self.disabled=True
        rest=remaining()
        if rest:
            self.wait(rest)

    def _observe(self,began,deadline):
        ended=self.clock()
        duration=max(0,ended-began)
        # Conservative running estimate; never assume faster than 100 ms.
        self.write_budget=max(0.10,self.write_budget*0.97,duration*1.5)
        if ended>deadline:
            self.overruns+=1
            self.disabled=True

    def reset(self):
        self.last_bitmap=None
        self.last_write=None
