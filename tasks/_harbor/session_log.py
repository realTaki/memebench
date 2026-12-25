"""Incremental visible native evidence for the Python Simple loop and submitter.

No provider payloads, hidden reasoning, or credential files are serialized.
The session log remains observation-only; scoring is independently verified.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import threading

PATH=Path("/tmp/memebench-session.jsonl")
FILES=Path("/tmp/memebench-session-files")
SENSITIVE=re.compile(r"^(authorization|auth|access[_-]?token|refresh[_-]?token|id[_-]?token|api[_-]?key|client[_-]?secret|password|secret|credentials?|cookie|encrypted[_-]?content|reasoning(?:_content)?|thinking(?:_content)?)$",re.I)
PRIVATE_PATH=re.compile(r"/run/memebench/native-auth\.json|(?:\.codex|\.pi/agent)/auth\.json|context-checkpoint-[a-f0-9-]+\.json|(?:^|[\s/'\"])\.env(?:[\s'\"]|$)",re.I)
ASSIGNMENT=re.compile(r"""((?:"|')?(?:access[_-]?token|refresh[_-]?token|id[_-]?token|api[_-]?key|client[_-]?secret|password|authorization|cookie|encrypted[_-]?content|thinking[_-]?signature)(?:"|')?\s*[:=]\s*)(?:"[^"\n]*"|'[^'\n]*'|[^\s,;}]+)""",re.I)

def clean_text(s):
    s=re.sub(r"\bBearer\s+[A-Za-z0-9._~+/=-]+","Bearer [redacted]",s,flags=re.I)
    s=re.sub(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+","[redacted JWT]",s)
    s=re.sub(r"\b(?:sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{15,}|github_pat_[A-Za-z0-9_]{15,})","[redacted key]",s)
    return ASSIGNMENT.sub(r"\1[redacted]",s)

def clean(value):
    if isinstance(value,str):return clean_text(value)
    if isinstance(value,(list,tuple)):return [clean(v) for v in value]
    if isinstance(value,dict):return {clean_text(str(k)):("[omitted: sensitive field]" if SENSITIVE.fullmatch(str(k)) else clean(v)) for k,v in value.items()}
    return value

def visible(value):
    if isinstance(value,str):return [{"type":"text","text":value}]
    if not isinstance(value,list):return []
    out=[]
    for piece in value:
        if not isinstance(piece,dict):continue
        kind=piece.get("type")
        if kind in ("text","input_text","output_text") and isinstance(piece.get("text"),str):out.append({"type":"text","text":piece["text"]})
        elif kind=="refusal" and isinstance(piece.get("refusal"),str):out.append({"type":"refusal","text":piece["refusal"]})
        elif kind=="input_image" and isinstance(piece.get("image_url"),str):out.append({"type":"image","data":piece["image_url"]})
        elif kind=="image" and isinstance(piece.get("data"),str):out.append({"type":"image","mime_type":piece.get("mimeType"),"data":piece["data"]})
    return out

class SessionLog:
    def __init__(self,path=PATH,files=FILES):
        self.path,self.files=Path(path),Path(files)
        self.lock=threading.Lock()
        self.seq=0;self.prior_event=None;self.failed=False;self.closed=False;self.protected=set();self.blobs=set()
        # Existing file is owner-private, created by the Harbor host. Only one
        # process writes at a time; the participant resumes after the child exits.
        with self.path.open("rb") as f:
            size=f.seek(0,2)
            if size:
                f.seek(max(0,size-131072));last=f.read()
                if not last.endswith(b"\n"):raise ValueError("Incomplete session log")
                previous=json.loads(last.splitlines()[-1]);self.seq=int(previous["seq"]);self.prior_event=previous.get("event")
        self.fd=os.open(self.path,os.O_APPEND|os.O_WRONLY|os.O_NOFOLLOW)

    def append(self,event,**body):
        with self.lock:
            if self.failed or self.closed:return
            try:
                payload=clean(body)
                raw=json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
                if len(raw)>65536:
                    key=next((k for k in ("result","content","text","visible_checkpoint","summary","args") if k in payload),None)
                    if key is not None:raw=json.dumps(payload[key],ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
                    digest=sha256(raw).hexdigest();name=digest+".json"
                    if digest not in self.blobs:
                        path=self.files/name
                        try:
                            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                            with os.fdopen(fd,"wb") as out:out.write(raw)
                        except FileExistsError:
                            if sha256(path.read_bytes()).hexdigest()!=digest:raise
                        self.blobs.add(digest)
                    ref={"file_ref":"session-files/"+name,"sha256":digest,"bytes":len(raw),"format":"json"}
                    if key is None:payload=ref
                    else:payload[key]=ref
                line=json.dumps({"seq":self.seq+1,"at":datetime.now(timezone.utc).isoformat(),"event":event,**payload},ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()+b"\n"
                if os.write(self.fd,line)!=len(line):raise OSError("Short session write")
                self.seq+=1
            except Exception:self.failed=True

    def message(self,role,message,*,agent="parent"):
        if c:=visible(message):self.append(role+"_message",agent=agent,content=c)

    def output(self,output,*,agent="parent"):
        for row in output:
            if row.get("type")=="message" and row.get("role")=="assistant":self.message("assistant",row.get("content"),agent=agent)

    def tool_call(self,call,agent):
        id=call.get("call_id")
        args=call.get("arguments")
        key=(agent,id)
        if PRIVATE_PATH.search(str(args)):self.protected.add(key)
        self.append("tool_call",agent=agent,id=id,name=call.get("name"),namespace=call.get("namespace"),args=args)

    def tool_result(self,call,result,agent):
        key=(agent,call.get("call_id"))
        if key in self.protected:
            self.protected.discard(key);payload={"omitted":"sensitive file output"}
        elif isinstance(result,str):payload={"text":result}
        else:payload={"content":visible(result)}
        self.append("tool_result",agent=agent,id=key[1],name=call.get("name"),result=payload)

    def close(self,status,*,event="harness_end"):
        self.append(event,status=status)
        if not self.closed:
            try:os.fsync(self.fd)
            except OSError:self.failed=True
            try:os.close(self.fd)
            except OSError:self.failed=True
            self.closed=True
        return {"events":self.seq,"complete":not self.failed}
