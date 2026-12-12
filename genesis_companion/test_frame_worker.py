import unittest
from threading import Event
from display_bridge import FrameCache,FrameWorker,Output

class WorkerTests(unittest.TestCase):
    def test_cache(self):
        now=[0]
        cache=FrameCache(clock=lambda:now[0])
        self.assertEqual(cache.read().intent,"release")
        frame=Output("frame",bytes([255])*1024,1)
        cache.publish(frame)
        now[0]=0.59
        self.assertEqual(cache.read(),frame)
        now[0]=0.6
        self.assertEqual(cache.read().intent,"release")
        with self.assertRaises(ValueError):
            cache.publish(Output("frame",b"bad",8))
        cache.clear()
        self.assertEqual(cache.read().intent,"release")

    def test_worker_never_calls_reader_on_owner_thread(self):
        published=Event()
        class Cache(FrameCache):
            def publish(self,output):
                super().publish(output)
                published.set()
        frame=Output("frame",bytes([255])*1024,8)
        worker=FrameWorker(reader=lambda:frame,cache=Cache())
        calls=[]
        try:
            worker.start()
            self.assertTrue(published.wait(2))
            self.assertEqual(worker.owner_tick(lambda:calls.append("original"),lambda value:calls.append(value)),("companion",8))
            self.assertEqual(calls[-1],frame.bitmap)
            with self.assertRaises(RuntimeError):
                worker.start()
        finally:
            self.assertTrue(worker.stop())
        self.assertEqual(worker.owner_tick(lambda:calls.append("original"),lambda value:calls.append(value)),("original",4))
        self.assertEqual(calls[-1],"original")

    def test_blocked_reader_releases_display(self):
        entered=Event()
        unblock=Event()
        def read():
            entered.set()
            unblock.wait(3)
            return Output("frame",bytes(1024),8)
        worker=FrameWorker(reader=read)
        try:
            worker.start()
            self.assertTrue(entered.wait(2))
            called=[]
            self.assertEqual(worker.owner_tick(lambda:called.append("original"),lambda _:called.append("frame")),("original",4))
            self.assertEqual(called,["original"])
        finally:
            unblock.set()
            worker.stop()

if __name__=="__main__":unittest.main()
