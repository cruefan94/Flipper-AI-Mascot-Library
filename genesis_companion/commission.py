"""Prepare local commissioning evidence and both OLED variants; never deploy.

Run as the normal Pi user. No sudo, package install, bus probes, service changes,
or model downloads. The output directory must not already exist.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path
import pi_audit
import pironman_stage

DRIVER_BLOB="b02ef2f5fbeac2b715fc5043c565a426d3d60186"
MAX_SOURCE=524288

def read_source(path):
    with Path(path).open("rb") as f:
        data=f.read(MAX_SOURCE+1)
    if len(data)>MAX_SOURCE:
        raise ValueError("Source too large")
    return data

def matches(raw,expected):
    lf=raw.replace(b"\r\n",b"\n")
    return expected in {pironman_stage.blob_sha(x) for x in (raw,lf,lf.replace(b"\n",b"\r\n"))}

def inspect_vendor(source):
    source=Path(source)
    result={"main_match":False,"driver_match":False,"staging_allowed":False,"reason":None}
    try:
        result["main_match"]=pironman_stage.fingerprint_matches(read_source(source))
        result["driver_match"]=matches(read_source(source.with_name("oled.py")),DRIVER_BLOB)
    except (OSError,ValueError):
        result["reason"]="Vendor source or OLED driver unavailable"
        return result
    if not (result["main_match"] and result["driver_match"]):
        result["reason"]="Installed vendor revision differs from reviewed upstream"
        return result
    result["staging_allowed"]=True
    result["reason"]="Both vendor files match; review-only staging available"
    return result

def verify_stage(directory):
    directory=Path(directory)
    manifest=json.loads((directory/"manifest.json").read_text())
    expected={"main.py.original","main.py","genesis_display_hook.py","genesis_display_bridge.py","genesis_display_refresh.py","review.diff"}
    if set(manifest["files"])!=expected or manifest.get("physical_activation") is not False:
        raise ValueError("Invalid staging manifest")
    for name,digest in manifest["files"].items():
        path=directory/name
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError("Staged file changed: "+name)
    raw=read_source(directory/"main.py.original")
    if hashlib.sha256(raw).hexdigest()!=manifest["original_sha256"]:
        raise ValueError("Original source checksum mismatch")
    _,patched=pironman_stage.transform(raw,manifest["fast_refresh"])
    if (directory/"main.py").read_text()!=patched:
        raise ValueError("Patch does not reproduce")
    # Manifest is an integrity check, not a signature or authorization.
    return True

def prepare(source,destination):
    if hasattr(os,"geteuid") and os.geteuid()==0:
        raise ValueError("Run commissioning as the normal user, not root")
    destination=Path(destination)
    destination.mkdir(mode=0o700,exist_ok=False)
    vendor=inspect_vendor(source)
    report={"schema":1,"vendor":vendor,"audit":pi_audit.audit(),
            "python_supported":sys.version_info>=(3,10),
            "pillow_installed":importlib.util.find_spec("PIL") is not None,
            "stage_variants":{},"physical_activation":False}
    if vendor["staging_allowed"] and report["python_supported"]:
        for name,fast in (("conservative",False),("fast-experimental",True)):
            try:
                path=pironman_stage.stage(source,destination/name,fast)
                report["stage_variants"][name]={"integrity_verified":verify_stage(path),"physical_tested":False}
            except (OSError,ValueError,SyntaxError,KeyError) as exc:
                report["stage_variants"][name]={"integrity_verified":False,"error":str(exc)}
    (destination/"commissioning.json").write_text(json.dumps(report,indent=2))
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="/opt/pironman/main.py")
    p.add_argument("--output",required=True)
    args=p.parse_args()
    try:
        report=prepare(args.source,args.output)
    except (OSError,ValueError) as exc:
        p.exit(1,"Commissioning not prepared: "+str(exc)+"\n")
    print("Vendor compatibility:",report["vendor"]["reason"])
    for name,result in report["stage_variants"].items():
        print(name,":", "verified" if result.get("integrity_verified") else "blocked")
    print("Report:",Path(args.output)/"commissioning.json")
    print("Physical activation: NOT PERFORMED. Existing Pi services unchanged.")

if __name__=="__main__":main()
