"""Bounded local operational evidence; never a source of model instructions."""
import json
import os
from pathlib import Path
import re
import stat

MAX_BYTES=262144
MAX_EVENTS=512
FIELDS=frozenset(('limit','offset','window_minutes','interval_seconds','window_end'))
KINDS={'str':'string','int':'integer','float':'number','bool':'boolean','NoneType':'null','dict':'object','list':'array'}

def emit(trace,event,**fields):
    # Observability failure never changes model input, acceptance, or scoring.
    if trace is not None:
        try:trace(event,**fields)
        except Exception:pass

def argument_shape(raw,schema):
    props=schema.get('properties',{})
    summary={'declared':{},'encoding':'invalid','unknown_fields':0}
    for key,prop in props.items():
        if key not in FIELDS:continue
        expected={k:prop[k] for k in ('type','minimum','maximum','default','maxLength')
                  if k in prop and (type(prop[k]) is int or prop[k] in ('integer','string'))}
        expected['required']=key in schema.get('required',())
        summary['declared'][key]={'expected':expected,'actual_type':'missing'}
    if not isinstance(raw,str) or len(raw)>4096:return summary
    try:args=json.loads(raw)
    except (ValueError,TypeError,RecursionError):return summary
    if not isinstance(args,dict):return summary
    summary['encoding']='object'
    summary['unknown_fields']=min(128,len(set(args)-set(props)))
    for key in summary['declared']:
        if key in args:summary['declared'][key]['actual_type']=KINDS.get(type(args[key]).__name__,'other')
    return summary

class LocalTrace:
    def __init__(self,root,spec):
        if not isinstance(spec,dict) or set(spec)!={'path','item','sample_id'}:
            raise ValueError('Invalid local trace declaration')
        if type(spec['item']) is not int or not 1<=spec['item']<=10000:
            raise ValueError('Invalid trace item')
        if not isinstance(spec['sample_id'],str) or not re.fullmatch(r'[A-Za-z0-9:_-]{1,256}',spec['sample_id']):
            raise ValueError('Invalid trace sample identifier')
        allowed=Path(root)/'processing/runtime/simple-agent-local-traces'
        path=Path(spec['path'])
        if not path.is_absolute() or path.resolve()!=path or allowed.resolve()!=allowed:
            raise ValueError('Local trace path must be canonical')
        if allowed not in path.parents or not re.fullmatch(r'[0-9]{5}\.jsonl',path.name):
            raise ValueError('Local trace path outside its private directory')
        parent=path.parent
        current=parent
        while current!=allowed.parent:
            st=current.stat()
            if st.st_uid!=os.getuid() or stat.S_IMODE(st.st_mode)&0o077:
                raise ValueError('Local trace directory must be owner-only')
            current=current.parent
        self.fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
        self.size=self.events=0;self.first_failure=False;self.failed=False;self.limited=False
        self('case_start',item=spec['item'],sample_id=spec['sample_id'])
    def __call__(self,event,**fields):
        if self.fd is None:return
        failure=fields.pop('failure',False)
        if failure and not self.first_failure:
            fields['first_failure']=True;self.first_failure=True
        if self.events>=MAX_EVENTS or self.size>=MAX_BYTES-8192:
            if self.limited:return
            self.limited=True;event='trace_limit';fields={}
        data=(json.dumps({'event':event,**fields},separators=(',',':'),allow_nan=False)+'\n').encode()
        if len(data)>8192:
            self.failed=True;return
        if self.size+len(data)>MAX_BYTES-128:
            if self.limited:return
            self.limited=True
            data=b'{"event":"trace_limit"}\n'
        try:
            n=os.write(self.fd,data);self.size+=n;self.events+=1
            if n!=len(data):self.failed=True
        except OSError:self.failed=True
    def close(self):
        if self.fd is not None:os.close(self.fd);self.fd=None

# Harbor-native local executable observation. This file contains no prompt,
# response, private rows, raw command literals, or credentials. It is an
# untrusted diagnostic artifact; the sealed evaluator receipt alone is scored.
NATIVE_PATH=Path("/tmp/memebench-native-tools.jsonl")
_NATIVE_LIMIT=262144
_NATIVE_PREFIX=8192
_native_limited=False
_NATIVE_WORDS=frozenset("""python python3 sqlite3 pandas numpy sklearn scipy statistics
    json csv pd np read_json read_csv json_normalize dataframe groupby agg aggregate
    mean median sum min max std quantile describe value_counts sort_values rolling
    corr fit predict print import from as for in if else open with
    jq awk grep sed cat head tail wc sort uniq cut tr ls find bash sh node Rscript
    cd pwd echo printf cut join paste select where count order limit offset group
    by distinct avg round case when then end linearregression randomforestclassifier""".lower().split())
_NATIVE_ERRORS=("ModuleNotFoundError","ImportError","Permission denied","FileNotFoundError",
                "command not found","SyntaxError","TypeError","ValueError","MemoryError",
                "No space left on device","timed out","Traceback")
_NATIVE_AGG=re.compile(r'^\s*["\']?(rows|count|mean|median|sum|std|min|max|unique|win_rate|mean_return|median_return|drawdown|pnl|total)\b["\']?\s*[:= ]\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*[,}]?\s*$',re.I|re.M)


def native_command_summary(command):
    """Allowlisted lexical shape, never arbitrary command literals."""
    import hashlib
    raw=command.encode("utf-8",errors="replace")
    words=[w.lower() for w in re.findall(r"[A-Za-z_][A-Za-z_0-9]*",command[:8192]) if w.lower() in _NATIVE_WORDS]
    return {"bytes":len(raw),"prefix_sha256":hashlib.sha256(raw[:_NATIVE_PREFIX]).hexdigest(),
            "hashed_bytes":min(len(raw),_NATIVE_PREFIX),"shape":" ".join(words[:64])}


def native_output_summary(path):
    import hashlib
    if not path.is_file():return None
    size=path.stat().st_size
    with path.open("rb") as f:data=f.read(_NATIVE_PREFIX)
    text=data.decode("utf-8",errors="replace")
    return {"bytes":size,"prefix_sha256":hashlib.sha256(data).hexdigest(),"hashed_bytes":len(data),
            "truncated":size>len(data),"errors":[k for k in _NATIVE_ERRORS if k.lower() in text.lower()],
            "aggregates":[{"name":m.group(1).lower(),"value":m.group(2)} for m in list(_NATIVE_AGG.finditer(text))[:8]]}


def _native_emit(row):
    global _native_limited
    if _native_limited:return
    if os.getenv("MEMEBENCH_HARBOR")!="1":return
    try:
        data=(json.dumps(row,separators=(",",":"),allow_nan=False)+"\n").encode()
        if len(data)>8192:return
        with os.fdopen(os.open(NATIVE_PATH,os.O_WRONLY|os.O_APPEND|os.O_NOFOLLOW),"ab",buffering=0) as f:
            size=os.fstat(f.fileno()).st_size
            if size+len(data)<=_NATIVE_LIMIT-128:f.write(data)
            else:
                marker=b'{"event":"trace_limit"}\n'
                if size+len(marker)<=_NATIVE_LIMIT:f.write(marker)
                _native_limited=True
    except Exception:pass


def native_start(command):
    import time
    from uuid import uuid4
    if os.getenv("MEMEBENCH_HARBOR")!="1":return None
    try:
        token=(uuid4().hex,time.monotonic())
        _native_emit({"event":"tool_start","tool":"local_shell","id":token[0],"at_ns":time.time_ns(),
                      "cwd":"/work","command":native_command_summary(command)})
        return token
    except Exception:return None


def native_end(token,code,stdout,stderr,exception=None):
    if token is None:return
    try:
        import time
        row={"event":"tool_end","tool":"local_shell","id":token[0],"at_ns":time.time_ns(),
             "elapsed_ms":round((time.monotonic()-token[1])*1000),"exit_code":code,
             "is_error":exception is not None or code!=0,"exception_type":type(exception).__name__ if exception else None,
             "stdout":native_output_summary(stdout),"stderr":native_output_summary(stderr)}
        _native_emit(row)
    except Exception:pass
