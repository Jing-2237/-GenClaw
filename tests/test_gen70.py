"""Offline invariants for the 70-prompt evaluation. No generation or remote calls."""
import json, unittest
from collections import Counter
from pathlib import Path
from gen70.analysis import mcnemar,holm,contrasts
from gen70.prepare import CODE,read,GUIDANCE,ARMS
from gen70.plans import plans
from benches.genevalpp import TAGS

class TestGen70(unittest.TestCase):
    def test_sample(self):
        rows=read(CODE/'cases.json')
        self.assertEqual(len(rows),70)
        self.assertEqual(len({r['id'] for r in rows}),70)
        self.assertEqual(Counter(r['category'] for r in rows),Counter({t:10 for t in TAGS}))
        self.assertFalse(any((r['meta']['line']-1)%40==0 for r in rows))
        prompts=read(CODE/'prompts.json')
        rewrite=read(CODE/'rewrite.json')
        self.assertEqual(set(prompts),set(plans()))
        self.assertEqual(set(prompts),set(read(CODE/'zh.json')))
        for r in rows:
            i=r['id']; p=prompts[i]; a=r['meta']['prompt']
            self.assertEqual(p,{'A':a,'B':rewrite[i],'C':a+'\n'+GUIDANCE,'D':a+'\n'+GUIDANCE})
    def test_exact_mcnemar(self):
        self.assertEqual(mcnemar(0,0),1)
        self.assertEqual(mcnemar(5,5),1)
        self.assertEqual(mcnemar(6,0),.03125)
        self.assertEqual(mcnemar(0,6),.03125)
        self.assertEqual(mcnemar(1,7),18/256)
    def test_holm(self):
        data=[{'p':v} for v in (.016,.1,.012,1.)]
        holm(data)
        self.assertEqual([x['p_holm'] for x in data],[.048,.2,.048,1])
    def test_bootstrap(self):
        data=read(CODE/'cases.json')
        scores={c['id']:{a:{'correct':int(a=='C')} for a in ARMS} for c in data}
        r=contrasts(data,scores,'C','A',200)
        self.assertEqual((r['pp'],r['wins'],r['lo'],r['hi']),(100,70,100,100))
        r=contrasts(data,scores,'A','D',200)
        self.assertEqual((r['ties'],r['p'],r['lo'],r['hi']),(70,1,0,0))
if __name__=='__main__':unittest.main()
