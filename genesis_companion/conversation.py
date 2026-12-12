"""Local conversational adapter. No cloud, tools, hardware commands or disk history."""
import os
import json
import http.client
from threading import Lock
from urllib.parse import urlsplit

PROFILES={
 "01":("Chibi Idol","Bright, cheerful, playful; enjoys music and celebrates small successes."),
 "02":("Classic Anime","Gentle, thoughtful, reassuring; speaks with calm warmth."),
 "05":("Android Core","Precise, analytical, concise; distinguishes facts from uncertainty."),
 "06":("Mechanic Girl","Practical, energetic, hands-on; explains repairs in plain language."),
 "09":("Tactical Operator","Focused, composed, mission-oriented; prioritizes safety and clarity."),
 "11":("School Uniform","Curious, upbeat, studious; enjoys explaining and learning."),
 "12":("Hacker Girl","Witty, resourceful, technically minded; respects authorization and privacy."),
 "14":("Medic AI","Caring, attentive, steady; encourages qualified help for medical issues.")
}
MAX_MESSAGE=1200
MAX_RESPONSE=4000
MAX_HISTORY=8

class ConversationError(Exception):
    pass

def endpoint():
    raw=os.environ.get("GENESIS_AI_URL","http://127.0.0.1:8080/v1/chat/completions")
    u=urlsplit(raw)
    if u.scheme!="http" or u.hostname not in ("127.0.0.1","::1") or u.username or u.password or u.query or u.fragment or u.path!="/v1/chat/completions":
        raise ConversationError("AI URL must be a literal loopback HTTP chat endpoint")
    try:
        return u.hostname,u.port or 80,u.path
    except ValueError as exc:
        raise ConversationError("Invalid AI port") from exc

def build_messages(character,message,history=()):
    if character not in PROFILES or not isinstance(message,str) or not 1<=len(message.strip())<=MAX_MESSAGE:
        raise ValueError("Invalid character or message")
    name,style=PROFILES[character]
    if not isinstance(history,(tuple,list)) or len(history)>MAX_HISTORY or len(history)%2:
        raise ValueError("Invalid history")
    clean=[]
    for i,item in enumerate(history):
        expected="user" if i%2==0 else "assistant"
        if not isinstance(item,dict) or set(item)!={"role","content"} or item["role"]!=expected or not isinstance(item["content"],str) or not 1<=len(item["content"])<=(MAX_MESSAGE if expected=="user" else MAX_RESPONSE):
            raise ValueError("Invalid history item")
        clean.append(dict(item))
    system=f"You are {name}, an original fictional adult Genesis AI companion from Northern Circuit Studios. {style} Reply in English, normally in one to three concise sentences suitable for spoken output. You are software, not a person. Do not claim feelings, sensor readings, access, or actions you cannot verify. You have no hardware control or external tools. Never imply that a requested command was executed. Respect safety, privacy and user autonomy."
    return [{"role":"system","content":system},*clean,{"role":"user","content":message.strip()}]

def complete(character,message,history=()):
    messages=build_messages(character,message,history)
    host,port,path=endpoint()
    payload=json.dumps({"model":os.environ.get("GENESIS_AI_MODEL","local"),"messages":messages,"max_tokens":180,"temperature":0.7,"stream":False}).encode()
    headers={"Content-Type":"application/json","Accept":"application/json"}
    key=os.environ.get("GENESIS_AI_KEY")
    if key:
        headers["Authorization"]="Bearer "+key
    connection=http.client.HTTPConnection(host,port,timeout=60)
    try:
        connection.request("POST",path,payload,headers)
        result=connection.getresponse()
        if result.status!=200:
            raise ConversationError(f"Local AI returned HTTP {result.status}")
        raw=result.read(262145)
        if len(raw)>262144:
            raise ConversationError("AI response exceeds size limit")
        data=json.loads(raw)
        reply=data["choices"][0]["message"]["content"]
        if not isinstance(reply,str) or not reply.strip():
            raise ConversationError("Local AI returned no text")
        return reply.strip()[:MAX_RESPONSE]
    except (OSError,http.client.HTTPException,ValueError,KeyError,IndexError,TypeError) as exc:
        raise ConversationError("Local AI unavailable or invalid response") from exc
    finally:
        connection.close()

CHAT_LOCK=Lock()
