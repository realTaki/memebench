"""Verify existing core full-evidence reports for three Q3 harness panels.

Uses only actual archived report, plan, batch, roster, decision and config
provenance. This does not rescore a model, launch inference, or expose case rows.
"""
from pathlib import Path
import argparse, json, hashlib, subprocess, math, os

ROOT = Path(__file__).resolve().parents[2]
MODEL = {'gpt-6-luna':'Luna','gpt-6.1-terra':'Terra','gpt-6.2-sol':'Sol','gpt-6.3-astra':'Astra'}
HARNESS = {'simple-agent':'Simple','pi-agent-session':'Pi','codex-sdk':'Codex'}
COHORTS = (
 ('ZeroShot','copy_trading_zeroshot','native-direct-pnl-v5-*-seed42-200.json',200,
 '0e1c13073630b40771a4c1a2c69f49a6a7363e99f1a26b85c1f1a75b3e01969b',
 '8a0d4213a4d455ad7e883f902b3101816e953be36357193aa5abe0f64161cf51'),
 ('Modeling','copy_trading_modeling','native-direct-pnl-v6-dynamic-*-seed42-500.json',500,
 '267b6ba7667fe6e4fbcba33d0fca3e0c63c7afd3033683e027bacdfc1672f4f8',
 '838d3bfd6e380f1379152c2a9aa3c8d6a2a74a581809311f6f5fc67f5a5876a5'))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def index_jobs(root):
    paths={}
    for base,dirs,_ in os.walk(root):
        p=Path(base);depth=len(p.relative_to(root).parts)
        for d in dirs[:]:
            if d.startswith(("copy_trading_modeling-","copy_trading_zeroshot-")):
                j=p/d
                if (j/'batch-plan.json').is_file():
                    paths.setdefault(d,[]).append(j)
                dirs.remove(d)
            elif depth>=4:dirs.remove(d)
    return paths


def actual_job(paths, d):
    job_id=d.get('job_id') or d.get('recovery',{}).get('resumed_job')
    candidates=paths.get(job_id,[]) if job_id else [p for j,ps in paths.items() if j.startswith('copy_trading_zeroshot-') for p in ps]
    if d['provenance']['batch_sha256'] is None:
        review=d['provenance'].get('completion_reconciliation',{})
        assert review.get('status')=='reviewed-evaluator-complete-offline-exact-verifier'
        match=[p for p in candidates if (p/'private/reviewed-modeling-completion.json').is_file() and sha(p/'private/reviewed-modeling-completion.json')==review['review_sha256']]
    else:
        match=[p for p in candidates if (p/'batch-result.json').is_file() and sha(p/'batch-result.json')==d['provenance']['batch_sha256']]
    assert len(match)==1,('Actual job receipt not uniquely recovered',job_id,len(match))
    return match[0]


def verify(jobs):
    files=[]
    for task,sub,pattern,n,ph,oh in COHORTS:
        for p in sorted((ROOT/'benchmarks'/sub).glob(pattern)):
            d=json.loads(p.read_text()); files.append((task,p,d,n,ph,oh))
    assert len(files)==24
    paths=index_jobs(jobs)
    receipt={'schema':'memebench-q3-full-core-harness-panels-v1','scope':'Reuses 24 previously verified current full-evidence core benchmark reports; no new inference, no pooled solo repeat or causal claim. Source/peer exposure across historic core jobs differs. Original Q3 three-model Simple joint comparisons retained separately.','task_rosters':{},'groups':{}}
    for task,p,d,n,ph,oh in files:
        v=d['provenance']; job=actual_job(paths,d); planp=job/'batch-plan.json'; batchp=job/'batch-result.json'
        assert sha(planp)==v['plan_sha256'],job.name
        plan=json.loads(planp.read_text())
        reviewed=v.get('completion_reconciliation')
        if reviewed:
            assert v['batch_sha256'] is None and not batchp.exists()
            reviewp=job/'private/reviewed-modeling-completion.json';assert sha(reviewp)==reviewed['review_sha256']
            exact=json.loads(reviewp.read_text());assert exact['original_harbor_status']=='STOP' and exact['model_calls']==0 and len(exact['artifact_hashes'])==25
            assert all(sha(job/rel)==digest for rel,digest in exact['artifact_hashes'].items())
            assert sha(job/'private/completion-reconciliation/reward.json')==reviewed['offline_verifier_reward_sha256']
            assert sha(job/'private/completion-reconciliation/test.sh')==reviewed['offline_verifier_script_sha256']
            rawm=json.loads((job/'private/mcp-evidence/result.json').read_text())['metrics']
        else:
            assert sha(batchp)==v['batch_sha256'],job.name
            b=json.loads(batchp.read_text());rawm=b['metrics'] if task=='ZeroShot' else b['receipt']['metrics']
        assert plan['size']==n and plan['seed']==42 and plan['task_instruction_sha256']==ph and plan['evidence_projection']=='full' and not plan['synthetic'],job.name
        assert (plan.get('queue_sha256') or plan.get('ordered_identity_sha256'))==oh,job.name
        for k,x in d['metrics'].items():
            assert k in rawm and math.isclose(x,rawm[k],abs_tol=1e-9,rel_tol=1e-9),(job.name,k,x,rawm.get(k))
        assert d['metrics']['scored_cases']==n
        model=v.get('requested_model',v.get('model')); harness=v.get('harness');assert model in MODEL and harness in HARNESS
        assert v['task_instruction_sha256']==ph
        cfg_raw=subprocess.check_output(['git','show',f'{plan["commit"]}:{plan["configuration"]}'],cwd=ROOT)
        cfg=json.loads(cfg_raw);assert cfg['harness']==harness and cfg['model']==model and cfg['reasoning_effort']=='medium'
        if task=='ZeroShot':
            lp=job/'private/decisions.json';rp=job/'private/roster.json';assert sha(lp)==v['ledger_sha256']==b['ledger_sha256']
            rows=json.loads(lp.read_bytes());assert len(rows)==n and sum(x['follow']for x in rows)==d['metrics']['followed_cases']
        else:
            lp=job/'private/mcp-evidence/ledger/decisions.jsonl';rp=job/'private/roster/roster.json'
            ep=job/'private/mcp-evidence/result.json';assert sha(ep)==v['evaluator_receipt_sha256']
            rows=[json.loads(x)for x in lp.read_bytes().splitlines()];assert len(rows)==n and sum(x['follow']for x in rows)==d['metrics']['followed_cases']
        assert sha(rp)==v['roster_sha256']==plan['roster_sha256']
        dataset=json.loads(rp.read_text())['dataset']
        assert dataset['version']==1 and dataset['task']['version']==(1 if n==200 else 2)
        if 'dataset' in plan:assert plan['dataset']==dataset
        name=HARNESS[harness];mn=MODEL[model]
        receipt['task_rosters'][task]={'count':n,'seed':42,'ordered_identity_sha256':oh,'instruction_sha256':ph,'dataset':dataset}
        group=receipt['groups'].setdefault(name,{}).setdefault(task,{})
        assert mn not in group
        group[mn]={'report':p.relative_to(ROOT).as_posix(),'report_sha256':sha(p),'job':job.name,'harness':harness,'model':model,'reasoning_effort':'medium','requested_model':model,'returned_model':v.get('returned_model'),'actual_code_commit':plan['commit'],'provider_block_policy':plan.get('provider_block_policy','older strict policy, no explicit prospective v1'),'execution_topology':plan.get('execution_topology'),'plan_sha256':sha(planp),'batch_sha256':v['batch_sha256'],'reviewed_completion':reviewed,'roster_sha256':sha(rp),'ledger_sha256':sha(lp),'metrics':d['metrics'],'configuration_sha256':hashlib.sha256(cfg_raw).hexdigest(),'all_follow':d.get('same_roster_all_follow')}
        print(name,task,mn,job.name,"verified")
    assert all(set(x)=={'Luna','Terra','Sol','Astra'}for a in receipt['groups'].values()for x in a.values())
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jobs',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    result=verify(a.jobs);a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('24/24 actual verified core profiles; scalar receipt SHA-256',sha(a.output))
