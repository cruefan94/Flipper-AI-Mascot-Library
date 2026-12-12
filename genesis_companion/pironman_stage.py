"""Prepare a reviewable patch for the original Pironman v2.0 only.
No root privileges, hardware operations, installation or service changes.
"""
import argparse
import ast
import difflib
import hashlib
import json
import shutil
from pathlib import Path

HERE=Path(__file__).resolve().parent
VENDOR_BLOB="c219f17bbe5db7f0559dd2fa06538d1fc54474ad"
HOOK_IMPORT="try:\n    from genesis_display_hook import image_or_original\nexcept Exception:\n    def image_or_original(image):\n        return image"
MARKER="# Genesis Companion Studio: normal OLED frame only"

def blob_sha(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def fingerprint_matches(raw):
    lf=raw.replace(b"\r\n",b"\n")
    return VENDOR_BLOB in {blob_sha(raw),blob_sha(lf),blob_sha(lf.replace(b"\n",b"\r\n"))}

def transform(raw,fast_refresh=False):
    if not fingerprint_matches(raw):
        raise ValueError("Unsupported vendor revision; no patch produced")
    source=raw.decode("utf-8").replace("\r\n","\n")
    tree=ast.parse(source)
    # Only the normal telemetry image call before the screen-off timer.
    anchor="            # draw the image buffer.\n            oled.image(image)\n            oled.display()"
    if source.count(anchor)!=1 or source.count("from oled import SSD1306_128_64")!=1:
        raise ValueError("Unexpected vendor display layout")
    patched=source.replace("from oled import SSD1306_128_64","from oled import SSD1306_128_64\n"+HOOK_IMPORT,1)
    patched=patched.replace(anchor,"            "+MARKER+"\n            oled.image(image_or_original(image))\n            oled.display()",1)
    if fast_refresh:
        sleep_anchor="        time.sleep(update_frequency)"
        if source.count(sleep_anchor)!=1:
            raise ValueError("Unexpected vendor idle window")
        refresh_import="try:\n    from genesis_display_hook import idle_sleep\nexcept Exception:\n    def idle_sleep(seconds, oled, original, allowed):\n        time.sleep(seconds)"
        patched=patched.replace(HOOK_IMPORT,HOOK_IMPORT+"\n"+refresh_import,1)
        fast_sleep="        if oled_ok and oled_stat:\n            idle_sleep(update_frequency, oled, image, lambda: oled_ok and oled_stat and (not power_key_ok or power_key.value != 0))\n        else:\n            time.sleep(update_frequency)"
        patched=patched.replace(sleep_anchor,fast_sleep,1)
    compile(patched,"main.py","exec")
    # Check that no other executable statement has changed.
    reverse=patched.replace("\n"+HOOK_IMPORT,"",1).replace("            "+MARKER+"\n            oled.image(image_or_original(image))\n            oled.display()",anchor,1)
    if fast_refresh:
        reverse=reverse.replace("\n"+refresh_import,"",1).replace(fast_sleep,sleep_anchor,1)
    if ast.dump(ast.parse(reverse))!=ast.dump(tree):
        raise ValueError("Unexpected changes outside normal OLED output")
    return source,patched

def stage(source,destination,fast_refresh=False):
    source=Path(source)
    with source.open("rb") as file:
        raw=file.read(524289)
    if len(raw)>524288:
        raise ValueError("Vendor source too large")
    original,patched=transform(raw,fast_refresh)
    dest=Path(destination)
    dest.mkdir(mode=0o700,parents=False,exist_ok=False)
    try:
        (dest/"main.py.original").write_bytes(raw)
        (dest/"main.py").write_text(patched,encoding="utf-8")
        for src,name in (("pironman_hook.py","genesis_display_hook.py"),("display_bridge.py","genesis_display_bridge.py"),("pironman_refresh.py","genesis_display_refresh.py")):
            shutil.copyfile(HERE/src,dest/name)
            compile((dest/name).read_text(),name,"exec")
        (dest/"review.diff").write_text("".join(difflib.unified_diff(original.splitlines(True),patched.splitlines(True),fromfile="original/main.py",tofile="staged/main.py")))
        manifest={"vendor_blob":VENDOR_BLOB,"original_sha256":hashlib.sha256(raw).hexdigest(),"physical_activation":False,"fast_refresh":fast_refresh,"files":{}}
        for path in sorted(dest.iterdir()):
            manifest["files"][path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2))
    except BaseException:
        shutil.rmtree(dest)
        raise
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",default="/opt/pironman/main.py")
    p.add_argument("--output",required=True)
    p.add_argument("--fast-refresh",action="store_true",help="Stage optional idle-window refresh candidate; hardware validation required")
    args=p.parse_args()
    try:
        result=stage(args.source,args.output,args.fast_refresh)
    except (OSError,ValueError,SyntaxError) as e:
        p.exit(1,"Not staged: "+str(e)+"\n")
    print("Prepared review-only integration:",result)
    print("Original retained. No vendor files or services changed.")

if __name__=="__main__":main()
