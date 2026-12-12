"""Read-only core review bundle verification. Never installs or activates artwork."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from animation import frame_at
from behaviour import Behaviour, CHARACTERS, STATES
from display_runtime import Renderer, BLANK
import packs

EVENTS={'listen':'listen','think':'think','talk':'talk','dance':'music','happy':'success','sad':'failure','sleep':'sleep','alert':'warning','wave':'greet'}

def require(condition, message):
    if not condition:
        raise ValueError(message)

def verify(path):
    path=Path(path)
    require(path.stat().st_size<=32_000_000,'Archive exceeds size limit')
    with ZipFile(path) as z:
        infos=z.infolist()
        names=[i.filename for i in infos]
        require(len(infos)<=512 and len(names)==len(set(names)),'Invalid archive entries')
        require(sum(i.file_size for i in infos)<=64_000_000,'Archive exceeds expanded size limit')
        require(all(i.file_size<=16_000_000 for i in infos),'Oversized archive member')
        require(z.testzip() is None,'Archive checksum failure')
        checks={}
        for line in z.read('SHA256SUMS.txt').decode('utf-8').splitlines():
            digest,name=line.split('  ',1)
            require(name not in checks and len(digest)==64,'Invalid checksum manifest')
            require(hashlib.sha256(z.read(name)).hexdigest()==digest,'Checksum mismatch: '+name)
            checks[name]=digest
        require(set(checks)=={i.filename for i in infos if not i.is_dir()}-{'SHA256SUMS.txt'},'Incomplete checksum inventory')
        routes_raw=json.loads(z.read('out/review-routes.json'))['routes']
        require(set(routes_raw)==set(CHARACTERS),'Unexpected characters')
        mapping={}
        library={}
        for ch in CHARACTERS:
            require(set(routes_raw[ch])==set(STATES),'Incomplete core states: '+ch)
            for state,k in routes_raw[ch].items():
                require(isinstance(k,str) and packs.ID.fullmatch(k),'Invalid pack ID')
                require(k not in library,'Core routes reuse a pack ID')
                pack=packs.parse(z.read('out/packs/'+k+'.json'))
                require(pack['id']==k and pack['character']==ch,'Pack identity mismatch')
                mapping[ch,state]=k;library[k]=pack
    catalog=[{'id':k,'character':p['character']} for k,p in library.items()]
    t=[0.0];clock=lambda:t[0];bh=Behaviour(clock);rr=Renderer(clock)
    frames_checked=mouth_checks=0
    for ch in CHARACTERS:
        settings={'character':ch,'mode':'companion','animation':'automatic','music':True}
        for state in STATES:
            bh.clear();rr.invalidate();t[0]=0
            if state!='idle':bh.signal(EVENTS[state],300)
            snapshot=bh.snapshot(settings,catalog,mapping);k=mapping[ch,state]
            require(snapshot['state']==state and snapshot['pack_id']==k,'State route failed')
            fs=packs.to_frames(library[k]);require(all(f.bitmap!=BLANK for f in fs),'Blank artwork')
            require(rr.render(settings,snapshot,library.__getitem__).bitmap==fs[0].bitmap,'First frame failed')
            elapsed=0
            for f in fs:
                t[0]=(elapsed+1)/1000
                output=rr.render(settings,snapshot,library.__getitem__)
                require(output.pack_id==k and output.bitmap==f.bitmap,'Timed frame failed')
                elapsed+=f.duration_ms;frames_checked+=1
            t[0]=(elapsed+1)/1000
            require(rr.render(settings,snapshot,library.__getitem__).bitmap==fs[0].bitmap,'Loop wrap failed')
            if state=='talk':
                require(len(fs)==3,'Talk requires three mouth positions')
                for amplitude,f in zip((0,.3,.8),fs):
                    require(rr.render(settings,snapshot,library.__getitem__,mouth=amplitude).bitmap==f.bitmap,'Mouth case failed');mouth_checks+=1
            if state=='dance':
                for phase in (0,.25,.5,.75):
                    require(rr.render(settings,snapshot,library.__getitem__,dance_phase=phase).bitmap==frame_at(fs,int(phase*elapsed)).bitmap,'Beat phase failed')
        bh.clear();bh.signal('music',300);bh.signal('talk',300);bh.signal('warning',300)
        safe_mapping={key:v for key,v in mapping.items() if key[1]!='alert'}
        s=bh.snapshot(settings,catalog,safe_mapping)
        require(s['state']=='alert' and s['pack_id'] is None,'Warning priority failed')
        require(rr.render(settings,s,library.__getitem__).reason=='Alert text fallback','Stock warning fallback failed')
        require(rr.render(dict(settings,mode='original'),s,library.__getitem__).intent=='release','Original release failed')
        require(rr.render(dict(settings,mode='off'),s,library.__getitem__).bitmap==BLANK,'Off failed')
        bh.clear();bh.signal('music',300)
        require(bh.snapshot(dict(settings,music=False),catalog,mapping)['state']=='idle','Music disable failed')
    return {'scope':'isolated software review only; no installation, approval or hardware validation','archive_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'checksums':len(checks),'core_routes_passed':len(mapping),'timed_frame_checks':frames_checked,'mouth_checks':mouth_checks,'characters':len(CHARACTERS),'warning_fallback_original_release_off_music_disable':'passed'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');a=p.parse_args();print(json.dumps(verify(a.archive),indent=2))
