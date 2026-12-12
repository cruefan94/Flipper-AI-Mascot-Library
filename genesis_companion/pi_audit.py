"""Read-only compatibility audit. No sudo, I2C probes, configuration or service changes."""
import glob
import ast
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

def read_text(path):
    try:
        return Path(path).read_text(errors="replace").strip().strip("\x00")
    except OSError:
        return None

def telemetry():
    data={"cpu_temp_c":None,"ram_percent":None,"disk_percent":None}
    # Pi CPU thermal zone; do not label an unknown sensor as CPU.
    for path in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):
        kind=read_text(path/"type")
        if kind not in ("cpu-thermal","cpu_thermal","x86_pkg_temp"):
            continue
        try:
            t=float(read_text(path/"temp"))/1000
            if -20<=t<=150:
                data["cpu_temp_c"]=t
                break
        except (TypeError,ValueError):
            pass
    mem=read_text("/proc/meminfo")
    if mem:
        try:
            fields={line.split(":")[0]:int(line.split(":")[1].split()[0]) for line in mem.splitlines() if ":" in line and line.split(":")[1].split()}
            if fields["MemTotal"]>0:
                data["ram_percent"]=round(100*(1-fields["MemAvailable"]/fields["MemTotal"]),1)
        except (KeyError,ValueError,IndexError):
            pass
    try:
        disk=shutil.disk_usage("/")
        data["disk_percent"]=round(100*disk.used/disk.total,1)
    except (OSError,ZeroDivisionError):
        pass
    return data

def command(args):
    if not shutil.which(args[0]):
        return {"status":"unavailable"}
    try:
        p=subprocess.run(args,capture_output=True,text=True,timeout=5,check=False)
        return {"status":"ok" if p.returncode==0 else "error","output":p.stdout[:12000]}
    except (OSError,subprocess.TimeoutExpired):
        return {"status":"unavailable"}

def inspect_display_source(root=Path("/opt/pironman")):
    """Fingerprint known vendor files without executing or exposing their contents."""
    result=[]
    for name in ("main.py","oled.py","pironman/main.py","pironman/oled.py"):
        path=Path(root)/name
        try:
            with path.open("rb") as source:
                raw=source.read(524289)
            if len(raw)>524288:
                continue
            node=ast.parse(raw,filename=str(path))
            symbols=[]
            for item in ast.walk(node):
                if isinstance(item,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                    if any(term in item.name.lower() for term in ("oled","display","screen","draw","fan","rgb")):
                        symbols.append({"name":item.name,"line":item.lineno})
            result.append({"path":str(path),"sha256":hashlib.sha256(raw).hexdigest(),"symbols":sorted(symbols,key=lambda x:x["line"])[:100]})
        except (OSError,SyntaxError,ValueError):
            continue
    return result

def display_owner_candidates(services):
    """Read selected systemd properties, never ExecStart arguments or environment."""
    result=[]
    roots={Path("/opt/pironman"),Path("/opt/pironman5")}
    for fields in services:
        unit=next((v for v in fields if isinstance(v,str) and re.fullmatch(r"[a-zA-Z0-9_.@-]+\.service",v)),None)
        if not unit or "pironman" not in unit.lower():
            continue
        data=command(["systemctl","show",unit,"--property=FragmentPath,WorkingDirectory,MainPID,ActiveState,SubState","--no-pager"])
        props={}
        for line in data.get("output","").splitlines():
            key,sep,value=line.partition("=")
            if sep and key in ("FragmentPath","WorkingDirectory","MainPID","ActiveState","SubState"):
                props[key]=value
        working=props.get("WorkingDirectory")
        if working and working.startswith("/") and working!="/":
            roots.add(Path(working))
        try:
            pid=int(props.get("MainPID","0"))
            if pid>0:
                cwd=Path("/proc")/str(pid)/"cwd"
                resolved=cwd.resolve(strict=True)
                if resolved!=Path("/"):
                    roots.add(resolved)
        except (OSError,ValueError,RuntimeError):
            pass
        result.append({"unit":unit,"status":data["status"],"properties":props})
    sources=[]
    seen=set()
    for root in sorted(roots,key=str):
        for candidate in inspect_display_source(root):
            if candidate["path"] not in seen:
                sources.append(candidate)
                seen.add(candidate["path"])
    return {"units":result,"source_candidates":sources}

def audit():
    units=command(["systemctl","list-units","--type=service","--all","--no-legend","--no-pager"])
    services=[x.strip().split()[:4] for x in units.get("output","").splitlines() if any(k in x.lower() for k in ("pironman","genesis","llama","ollama","bluetooth","pipewire","wireplumber"))]
    owner=display_owner_candidates(services)
    return {"platform":platform.system(),"architecture":platform.machine(),"python":platform.python_version(),
            "board":read_text("/proc/device-tree/model"),"os_release":read_text("/etc/os-release"),
            "telemetry":telemetry(),"i2c_devices":sorted(glob.glob("/dev/i2c-*")),"spi_devices":sorted(glob.glob("/dev/spidev*")),
            "services":services,"service_query":units["status"],
            "audio_tools":{x:bool(shutil.which(x)) for x in ("arecord","aplay","pactl","wpctl","bluetoothctl")},
            "audio_capture":command(["arecord","-l"]),"audio_playback":command(["aplay","-l"]),
            "vendor_source_candidates":owner["source_candidates"],"display_owner_candidates":owner["units"],"oled_owner_verified":False,"physical_activation_allowed":False,
            "note":"Device presence does not prove OLED controller, address, ownership, or audio compatibility."}

if __name__=="__main__":
    if sys.platform!="linux":
        print("Pi audit is intended for Linux; results may be incomplete.",file=sys.stderr)
    print(json.dumps(audit(),indent=2))
