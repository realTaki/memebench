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
        expected={k:prop[k] for k in ('type','minimum','maximum','default')
                  if k in prop and (type(prop[k]) is int or prop[k] in ('integer','string'))}
        if prop.get('type')=='string':expected['maxLength']=128
        expected['required']=key in schema.get('required',())
        summary['declared'][key]={'expected':expected,'actual_type':'missing'}
    if not isinstance(raw,str) or len(raw)>4096:return summary
    try:args=json.loads(raw)
    except (ValueError,TypeError):return summary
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
