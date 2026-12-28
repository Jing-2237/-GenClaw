"""Read-only audit of Pictor-Handoff.zip. Python 3.8+, NumPy. No imported archive code.
Usage: python audit.py PATH_TO_ZIP [OUTPUT_DIR]
Produces CSV tables and a JSON record. Uses only the scores in the zip, no GPU or API.
"""
from pathlib import Path
from collections import Counter, defaultdict
import csv, hashlib, io, json, math, re, struct, sys, zipfile, zlib
import numpy as np

if not __debug__:
    raise RuntimeError("Run without -O so the integrity checks remain active.")
if len(sys.argv) not in (2, 3):
    sys.exit(__doc__)
out = Path(sys.argv[2] if len(sys.argv) == 3 else ".")
out.mkdir(exist_ok=True, parents=True)
z = zipfile.ZipFile(sys.argv[1])
p = 'Pictor-Handoff/'
raw = lambda f: z.read(p+f)
txt = lambda f: raw(f).decode('utf-8-sig')
js = lambda f: json.loads(txt(f))
jl = lambda f: [json.loads(s) for s in txt(f).splitlines() if s.strip()]
csvin = lambda f: list(csv.DictReader(io.StringIO(txt(f), newline='')))
sha = lambda b: hashlib.sha256(b).hexdigest()
def export(f, rows):
    with (out/f).open('w', encoding='utf-8-sig', newline='') as handle:
        w=csv.DictWriter(handle, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

names = {f[len(p):] for f in z.namelist() if f.startswith(p)}
checks = {s[66:]:s[:64] for s in txt('SHA256SUMS').splitlines()}
assert len(names) == len(z.namelist()) and set(checks) == names-{'SHA256SUMS'}
for f, digest in checks.items():
    assert sha(raw(f)) == digest, f
audit = dict(snapshot=js('SNAPSHOT.json')['snapshot'], files=len(names), checked_files=len(checks),
             archive_sha256=sha(Path(sys.argv[1]).read_bytes()))
print('Internal checksums:',len(checks),flush=True)
M = ['Base','Reproduced-SFT','Official-SFT','Official-GRPO']
S = 'runs/eval/summary/'
E = 'runs/evidence/'
T = 'runs/sft-qwen3.8-27b/'
C = T+'checkpoint-2200/'
ck = js(C+'CHECKPOINT_COMPLETE.json')
state = js(C+'trainer_state.json')
assert state['global_step']==ck['global_step']==2200 and state['max_steps']==2400
assert sha(raw(C+'trainer_state.json'))==ck['files']['trainer_state.json']['sha256']
manifest = js('data/sft/geneval-flux/manifest.json')
assert ck['training_data_sha256'] == manifest['outputs']['train.jsonl']
for step in range(200,2201,200):
    rec=js(E+'checkpoints/checkpoint-'+str(step))
    assert rec['global_step']==step and rec['world_size']==8 and rec['training_data_sha256']==ck['training_data_sha256']
for split,num in (('train',35000),('validation',191)):
    records=csvin(E+split+'-tokens.csv')
    assert len(records)==num
    assert all(int(r['masked'])+int(r['supervised_with_eos'])==int(r['total'])<=8192 for r in records)
    lengths=np.array([int(r['total']) for r in records])
    audit[split+'_length']=dict(rows=num,p50=float(np.median(lengths)),p95=float(np.percentile(lengths,95)),max=int(lengths.max()))
hist=state['log_history']
loss=csvin(E+'loss.csv')
assert len(hist)==len(loss)==440
for i,(h,r) in enumerate(zip(hist,loss),1):
    step=h['step']
    assert step==i*5 and all(h[k]==float(r[k]) for k in ('step','loss','grad_norm','learning_rate'))
    scale=min((step-1)/30,(2400-step+1)/2370)
    assert abs(h['learning_rate']-1.4e-4*scale)<1e-12
tp=csvin(E+'throughput.csv')
assert len(tp)==440
sums={k:sum(int(r[k]) for r in tp) for k in ['examples','tokens','supervised']}
assert all(v==js(E+'throughput.json')[k] for k,v in sums.items())
audit['training']=dict(**sums, loss50=[float(np.mean([a['loss'] for a in hist[i:i+10]])) for i in range(0,440,10)],
       final_lr=hist[-1]['learning_rate'], peak_logged_grad=max(a['grad_norm'] for a in hist),
       monitored_gpu_hours_all=sum(float(r['monitored_hours']) for r in csvin(E+'resources.csv')),
       peak_mib=max(int(r['peak_mib']) for r in csvin(E+'resources.csv')),families=manifest['family_counts'])
# Alignment and scoring checks.
prompts={}
for source in ('endpoint','dpg','wise'):
    for a in jl('data/eval/'+source+'-cases.jsonl'):
        assert a['case_id'] not in prompts and a['rollout']==0
        prompts[a['case_id']]=a
assert len(prompts)==3565
idx={m:{} for m in M}
for r in csvin(E+'cases.csv'):
    k,m=r['case'],r['model']
    a=prompts[k]
    assert k not in idx[m] and a['seed']==int(r['seed']) and a['benchmark']==r['benchmark']
    assert r['prompt_sha256']==sha(a['prompt'].encode())
    r['has']=r['status'] in ('ok','blank')
    assert r['has']==bool(r['image_sha256'])==bool(r['image'])
    idx[m][k]=r
assert all(set(idx[m])==set(prompts) for m in M)
audit['aligned_records']=sum(map(len,idx.values()))
audit['images_indexed']=sum(r['has'] for v in idx.values() for r in v.values())
audit['unique_prompts']=len({x['prompt'] for x in prompts.values()})
def ids(ds):
    return sorted(k for k,a in prompts.items() if a['benchmark']==ds)
g=ids('geneval2')
d=[k for k in ids('dpg') if prompts[k]['item_id']!='partiprompts97']
assert (len(g),len(d))==(800,1064)
skills=['count','object','attribute','position','verb']
samples,main,details=[],[],[]
judges=set()
n_atoms=ge_n=0
counts=Counter()
for m in M:
    settings=[]
    for sub,ds,n in [('eval','bench',1500),('eval-bench','dpg,wise',2065)]:
        conf=js('runs/'+sub+'/'+m+'/config.json')
        assert conf['protocol_sha256']==sha(raw('data/eval/protocol.json'))
        assert conf['sets']==ds and conf['cases']==n and conf['every']==1 and conf['dtype']=='bfloat16' and conf['spec_k']==4
        assert conf['sampling']=={k:v for k,v in js('data/eval/protocol.json')['generation'].items() if k!='max_num_seqs'}
        settings.append(conf['policy']['sha256sums'])
    assert len(set(settings))==1
    flags=js('runs/bench/'+m+'-flagged.json')
    rr=idx[m]
    for k in g:
        r,a=rr[k],prompts[k]
        if r['has']:
            j=js('runs/eval/'+m+'/geneval/scores/'+k+'.json')
            assert all(j[t]==a[t] for t in ['case_id','atom_count','skills','prompt_id'])
            assert j['image_sha256']==r['image_sha256'] and j['render_status']==r['status']
            judges.add((j['judge']['model'],j['judge']['revision'],j['judge']['official_sha256']))
            v=j['atoms']
            assert len(v)==len(a['skills'])==len(a['vqa_list']) and min(v)>=0
            gm=math.exp(sum(map(math.log,v))/len(v)) if all(v) else 0.
            am=sum(v)/len(v)
            for key,x in [('gm',gm),('am',am)]:
                assert abs(j[key]-x)<1e-12 and abs(float(r[key])-x)<1e-12
            n_atoms+=len(v)
            ge_n+=1
        else:
            assert r['judged']=='no_image' and not r['am'] and not r['gm']
            gm=am=0.
            v=[0.]*len(a['skills'])
        r.update(GM=gm*100,AM=am*100,atoms=v)
        for sk in skills:
            r[sk]=sum(x*100 for x,s in zip(v,a['skills']) if s==sk)
    dp=jl('runs/bench/dpg/'+m+'/dpg-mplug-large/answers-0of1.jsonl')
    assert len(dp)==1065 and {a['row_id'] for a in dp}==set(ids('dpg'))
    for a in dp:
        k=a['row_id']
        r=rr[k]
        assert a['item_id']==prompts[k]['item_id'] and a['status']==r['judged']
        assert (r['flagged']=='True')==(k in flags.get('dpg',[]))
        if k not in d:
            assert a['status']=='official_unscorable' and not r['dpg']
            continue
        assert r['has']==(a['status']=='scored')
        score=0 if r['flagged']=='True' else a['score']
        assert abs(score-float(r['dpg']))<1e-12
        r.update(DPG=100*score,width=a.get('resolution'))
    for k in ids('prism'):
        r=rr[k]
        if r['judged']=='scored':
            j=js('runs/eval/'+m+'/prism/scores/'+k+'.json')
            assert j['image_sha256']==r['image_sha256'] and j['case_id']==k
            assert all(float(r[t])==j[t] for t in ('alignment','aesthetic'))
            counts[j['category']]+=1
    for ds in ['geneval2','dpg','prism','wise']:
        rows=[rr[k] for k in ids(ds)]
        status=Counter(r['status'] for r in rows)
        valid=sum(r['has'] if ds in ('geneval2','prism') else r['status']=='ok' and r['flagged']=='False' for r in rows)
        samples.append(dict(model=m,dataset=ds,n=len(rows),images=sum(r['has'] for r in rows),
          valid=valid,valid_percent=100*valid/len(rows),code_error=status['code_error'],timeout=status['timeout'],
          low_variance=status['blank'],flagged=sum(r['flagged']=='True' for r in rows),truncated=sum(r['finish']=='length' for r in rows),
          mean_tokens=sum(int(r['tokens']) for r in rows)/len(rows),scored=sum(r['judged']=='scored' for r in rows)))
    def mean(metric,pool,rendered=False):
        return float(np.mean([rr[k][metric] for k in pool if not rendered or rr[k]['has']]))
    record={'model':m, 'GM':mean('GM',g),'AM':mean('AM',g),'rendered_GM':mean('GM',g,True),'rendered_AM':mean('AM',g,True),
            'DPG':mean('DPG',d),'rendered_DPG':mean('DPG',d,True)}
    record['valid_pct']=samples[-4]['valid_percent']
    record['DPG_valid_pct']=samples[-3]['valid_percent']
    ref=next(r for r in csvin(S+'measured.csv') if r['model']==m)
    assert all(abs(float(ref[k])-record[k])<=0.000051 for k in ('GM','AM','rendered_GM','rendered_AM','valid_pct'))
    ref=next(r for r in csvin(S+'extra.csv') if r['model']==m)
    assert all(abs(float(ref[k])-record[q])<1e-9 for k,q in [('score','DPG'),('valid_pct','DPG_valid_pct'),('rendered_mean','rendered_DPG')])
    main.append(record)
    for sk in skills:
        den=sum(prompts[k]['skills'].count(sk) for k in g)
        details.append(dict(model=m,metric=sk,prompts=sum(sk in prompts[k]['skills'] for k in g),denominator=den,score=sum(rr[k][sk] for k in g)/den))
    for count in range(3,11):
        subset=[k for k in g if prompts[k]['atom_count']==count]
        details.append(dict(model=m,metric='GM_'+str(count),prompts=len(subset),denominator=len(subset),score=mean('GM',subset)))
assert len(judges)==1
audit.update(judge=list(judges)[0],geneval_scores=ge_n,scored_atoms=n_atoms,prism_categories=counts,
 dpg_width={m:Counter(idx[m][k]['width'] for k in d if idx[m][k]['has']) for m in M})
export('metrics.csv',main)
export('render.csv',samples)
export('skills.csv',details)
for r in main: print(r)
audit['api']=Counter(str(a.get('http',a['event'])) for a in jl('runs/online/events.jsonl'))
audit['prism_decisions']=sum('/prism/evidence/' in f and f.endswith('.judgement.json') for f in names)
gallery=[]
for k in list(prompts)[:1500:50]:
    for m in M:
        f=S+'comparison/'+m+'-'+k+'.png'
        r=idx[m][k]
        assert (f in names)==r['has']
        if r['has']:
            assert sha(raw(f))==r['image_sha256'] and struct.unpack('>II',raw(f)[16:24])==(512,512)
            gallery.append(f)
audit['gallery_hashes']=len(gallery)
print('Scoring and indexed samples checked.',flush=True)
# Independent paired percentile bootstrap, in batches. Keep all subquestions within a prompt.
pairs,split_results=[],[]
for ref in csvin(S+'paired.csv') + csvin(S+'extra-paired.csv'):
    a,b=ref['before'],ref['after']
    mode=ref['mode']
    metric=ref.get('metric','DPG')
    label='dpg:score' if metric=='DPG' else 'GenEval2:'+metric
    seed=zlib.crc32(f'{a}:{b}:{label}'.encode())
    # Compute self-trained minus official SFT throughout, reusing the archive seed.
    if a==M[1] and b==M[2]:
        a,b,sign=b,a,-1
    else:
        sign=1
    ca,cb=idx[a],idx[b]
    pool=d if metric=='DPG' else g
    if mode=='joint':
        pool=[k for k in pool if ca[k]['has'] and cb[k]['has']]
    key=metric
    if metric.startswith('GM,'):
        pool=[k for k in pool if prompts[k]['atom_count']==int(metric.split()[1])]
        key='GM'
    if metric.startswith('skill'):
        key=metric.split()[1]
    n=len(pool)
    assert n==int(ref['prompts'])
    denom=np.array([prompts[k]['skills'].count(key) for k in pool],float) if key in skills else np.ones(n)
    delta=np.array([cb[k][key]-ca[k][key] for k in pool])
    diff=delta.sum()/denom.sum()
    rng=np.random.default_rng(seed)
    boot=[]
    for it in range(40):
        draw=rng.integers(0,n,(250,n))
        boot.extend(delta[draw].sum(axis=1)/(denom[draw].sum(axis=1) if key in skills else n))
    lo,hi=np.percentile(boot,[2.5,97.5])
    expected=np.array([float(ref[q]) for q in ('diff','lo','hi')])
    if sign<0: expected=-expected[[0,2,1]]
    assert np.max(abs(expected-[diff,lo,hi]))<=0.000051,(a,b,metric,mode,expected,[diff,lo,hi])
    pairs.append(dict(target=b,reference=a,metric=metric,mode=mode,n=n,delta=diff,lo95=lo,hi95=hi,seed=seed))
    if mode=='all' and metric in ('GM','DPG'):
        masks=[np.array([ca[k]['has']==u and cb[k]['has']==v for k in pool]) for u,v in [(True,True),(False,True),(True,False),(False,False)]]
        joint,new,lost,neither=masks
        timeout=np.array(['timeout' in [ca[k]['status'],cb[k]['status']] for k in pool])
        values=dict(target=b,reference=a,metric=metric,n=n,both=int(joint.sum()),target_only=int(new.sum()),ref_only=int(lost.sum()),
              neither=int(neither.sum()),delta=diff,shared_mean=delta[joint].mean(),shared_contrib=delta[joint].sum()/n,
              target_only_contrib=delta[new].sum()/n,ref_only_contrib=delta[lost].sum()/n,one_sided_net=delta[~joint].sum()/n,
              shared_MAE=np.abs(delta[joint]).mean(),shared_abs_gt50=int((np.abs(delta[joint])>50).sum()),
              shared_win_gt50=int((delta[joint]>50).sum()),shared_loss_gt50=int((delta[joint]<-50).sum()),
              timeout_cases=int(timeout.sum()),timeout_contrib=delta[timeout].sum()/n)
        split_results.append(values)
        if metric=='DPG' and b==M[3]:
            same=joint & np.array([ca[k]['width']==cb[k]['width'] for k in pool])
            audit['width_diagnostics']={'same_n':int(same.sum()),'unequal_n':int((joint & ~same).sum()),'same_delta':delta[same].mean(),'unequal_delta':delta[joint & ~same].mean()}
assert len(pairs)==128
audit['n_verified_intervals']=len(pairs)
export('paired_ci.csv',pairs)
export('decomposition.csv',split_results)
# Case-level review. Keep fixed gallery sampling separate from post-hoc selection.
review=[]
for k in g:
    a=prompts[k]
    item=dict(case=k,prompt=a['prompt'],atom_count=a['atom_count'],n_questions=len(a['skills']),seed=a['seed'],in_gallery=k in list(prompts)[:1500:50])
    for m in M:
        r=idx[m][k]
        item[m+'_GM']=r['GM']
        item[m+'_status']=r['status']
        item[m+'_tokens']=int(r['tokens'])
    both=idx[M[1]][k]['has'] and idx[M[2]][k]['has']
    item['sft_both_rendered']=both
    item['self_minus_official']=item[M[1]+'_GM']-item[M[2]+'_GM']
    item['grpo_minus_official_sft']=item[M[3]+'_GM']-item[M[2]+'_GM']
    if both:
        ds=np.array(idx[M[1]][k]['atoms'])-np.array(idx[M[2]][k]['atoms'])
        i=int(np.argmax(abs(ds)))
        item.update(largest_atom_gap_question=a['vqa_list'][i][0],expected_answer=a['vqa_list'][i][1],atom_delta_pp=ds[i]*100)
    else:
        item.update(largest_atom_gap_question='',expected_answer='',atom_delta_pp='')
    review.append(item)
review.sort(key=lambda x:(x['sft_both_rendered'],abs(x['self_minus_official'])),reverse=True)
export('case_review.csv',review)
count_detail=[]
audit['judge_diagnostics']={}
for m in M:
    anomalies=[]
    totals=0
    temp=defaultdict(list)
    for k in g:
        a,r=prompts[k],idx[m][k]
        triples=list(zip(a['skills'],a['vqa_list'],r['atoms']))
        numbers=[(q[9:-18],ans,val) for sk,(q,ans),val in triples if sk=='count']
        objs=[(q[14:-14],val) for sk,(q,ans),val in triples if sk=='object']
        assert len(numbers)==len(objs)
        for (name,ans,val),(thing,v) in zip(numbers,objs):
            assert name==thing
            temp[ans].append(val*100)
            if r['has']:
                totals+=1
                if val>0.90 and v<0.10:
                    anomalies.append(k)
    audit['judge_diagnostics'][m]=dict(rendered_count_object_pairs=totals,count_gt90_object_lt10=len(anomalies),affected_prompts=len(set(anomalies)))
    for num,label in enumerate('one two three four five six seven'.split(),1):
        count_detail.append(dict(model=m,expected_count=num,n=len(temp[label]),score=np.mean(temp[label])))
export('count_by_target.csv',count_detail)
(out/'audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False),encoding='utf-8')
print('Verified intervals:',len(pairs),'| Gallery hashes:',len(gallery),'| Tables in',out.resolve())
z.close()
