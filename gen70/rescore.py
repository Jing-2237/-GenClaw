"""Optional separate official-judge pass. Never modifies the local blind scores."""
import argparse
from .prepare import OUT, BASE, ARMS, ge, collect, write, read, digest
from backend import make_judge, judge_settings

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--execute',action='store_true',help='Issue billable GPT-4.1 requests')
    parser.add_argument('--limit',type=int,default=280)
    args=parser.parse_args()
    if not 1<=args.limit<=280:parser.error('expected --limit 1..280')
    dest=OUT/'official-rescore.json'
    tasks=[];results=read(dest,{})
    inv={(r['id'],r['arm']):r['sha256'] for r in read(OUT/'inventory.json').values()}
    for case in collect():
        uid=case['id']
        for arm in ARMS:
            path=OUT/'images'/arm/(uid+'.png')
            if (uid,arm) not in inv: continue
            h=digest(path)
            if h!=inv[uid,arm]:raise ValueError('unexpected image hash')
            if arm in results.get(uid,{}):
                if results[uid][arm]['sha256']!=h:raise ValueError('stale score')
                continue
            tasks.append((case,arm,path,h))
    print(f'Pending eligible calls {len(tasks)}. This run at most {min(args.limit,len(tasks))}.')
    if not args.execute or not tasks: return
    if not judge_settings()[1]:parser.error('Missing JUDGE_API_KEY or OPENAI_API_KEY')
    judge=make_judge('gpt-4.1')
    for case,arm,path,h in tasks[:args.limit]:
        result=ge.score(BASE,case,path,judge)
        results.setdefault(case['id'],{})[arm]={**result,'model':'gpt-4.1','sha256':h}
        tmp=dest.with_suffix('.tmp')
        write(tmp,results)
        tmp.replace(dest)
if __name__=='__main__':main()
