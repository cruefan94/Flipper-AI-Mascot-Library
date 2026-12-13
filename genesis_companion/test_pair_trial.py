import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from animation import Frame
from behaviour import Behaviour
from display_runtime import Renderer
import packs
import pair_trial

def fixture(root):
    root=Path(root)
    (root/"packs").mkdir()
    manifest={"schema":1,"characters":pair_trial.PAIR,"packs":{},"choices":{},"routes":{}}
    names=("idle","speech","happy","thinking","sad","sleepy")
    for c in pair_trial.PAIR:
        manifest["choices"][c]={}
        for name in names:
            k=f"test-{c}-{name}"
            frames=[Frame(hashlib.sha256((k+str(i)).encode()).digest()*32,150) for i in range(3 if name=="speech" else 2)]
            raw=json.dumps(packs.from_frames(k,k,c,frames)).encode()
            (root/"packs"/(k+".json")).write_bytes(raw)
            manifest["packs"][k]=hashlib.sha256(raw).hexdigest()
            manifest["choices"][c][name]=k
        for state,name in {"idle":"idle","listen":"idle","think":"thinking","talk":"speech","happy":"happy","sad":"sad","sleep":"sleepy","wave":"happy"}.items():
            manifest["routes"][c+":"+state]=manifest["choices"][c][name]
    (root/"pair-manifest.json").write_text(json.dumps(manifest))
    return manifest

class PairTrialTests(unittest.TestCase):
    def test_prepare_reuse_and_protect_original(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);bundle=root/"bundle";bundle.mkdir()
            m=fixture(bundle)
            original=root/"normal-studio";original.mkdir();(original/"settings.json").write_text("preserve")
            p,_=pair_trial.prepare(bundle,root/"isolated")
            self.assertEqual(json.loads((p/"routes.json").read_text()),m["routes"])
            self.assertEqual(pair_trial.prepare(bundle,root/"isolated")[0],p)
            self.assertEqual((original/"settings.json").read_text(),"preserve")
            k=next(iter(m["packs"]))
            (p/"packs"/(k+".json")).write_text("changed")
            with self.assertRaises(ValueError):pair_trial.prepare(bundle,root/"isolated")
            self.assertEqual((p/"packs"/(k+".json")).read_text(),"changed")
    def test_reject_wrong_character_warning_and_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);m=fixture(root);path=root/"pair-manifest.json"
            m["routes"]["01:alert"]=m["choices"]["01"]["happy"];path.write_text(json.dumps(m))
            with self.assertRaises(ValueError):pair_trial.load_bundle(root)
            del m["routes"]["01:alert"]
            old=m["routes"]["01:talk"];m["routes"]["01:talk"]=m["choices"]["11"]["speech"];path.write_text(json.dumps(m))
            with self.assertRaises(ValueError):pair_trial.load_bundle(root)
            m["routes"]["01:talk"]=old;path.write_text(json.dumps(m))
            (root/"packs"/(old+".json")).write_bytes(b"tamper")
            with self.assertRaises(ValueError):pair_trial.load_bundle(root)
    def test_actual_renderer_core_states_and_original(self):
        with tempfile.TemporaryDirectory() as d:
            m=fixture(d);_,_,raw=pair_trial.load_bundle(d)
            library={k:packs.parse(v) for k,v in raw.items()}
            routes={tuple(k.split(":")):v for k,v in m["routes"].items()}
            catalog=[{"id":k,"character":v["character"]} for k,v in library.items()]
            for c in pair_trial.PAIR:
                bh=Behaviour();renderer=Renderer()
                settings={"character":c,"mode":"companion","animation":"automatic","music":True}
                for event,state in [(None,"idle"),("listen","listen"),("think","think"),("talk","talk"),("success","happy"),("failure","sad"),("sleep","sleep"),("greet","wave")]:
                    bh.clear()
                    if event:bh.signal(event,30)
                    snap=bh.snapshot(settings,catalog,routes)
                    out=renderer.render(settings,snap,library.__getitem__)
                    self.assertEqual(out.pack_id,routes[c,state])
                    self.assertEqual(len(out.bitmap),1024)
                bh.signal("warning",30)
                snap=bh.snapshot(settings,catalog,routes)
                self.assertEqual(renderer.render(settings,snap,library.__getitem__).reason,"Alert text fallback")
                self.assertEqual(renderer.render(dict(settings,mode="original"),snap,library.__getitem__).intent,"release")
    def test_pair_page(self):
        with tempfile.TemporaryDirectory() as d:
            m=fixture(d)
            page=pair_trial.pair_html('<h1>Genesis Companion Studio</h1><option value="02">Classic Anime</option>',m)
            self.assertNotIn('<option value="02">',page)
            self.assertIn("pairplay",page)
            self.assertIn("chibi-idol-dance",page)

if __name__=="__main__":unittest.main()
