import sys,types,time
for m in("pygraphviz",):
    sys.modules[m]=types.ModuleType(m)
sk=types.ModuleType("scikeras");wr=types.ModuleType("scikeras.wrappers")
class KerasClassifier:
    def __init__(self,*a,**k):pass
    def fit(self,*a,**k):pass
    def score(self,*a,**k):pass
    def _fit_keras_model(self,*a,**k):pass
wr.KerasClassifier=KerasClassifier;sk.wrappers=wr;sys.modules["scikeras"]=sk;sys.modules["scikeras.wrappers"]=wr
sys.path.insert(0,"mlsrc")
import numpy as np,pandas as pd
from mlinspect import PipelineInspector
from mlinspect.checks import NoBiasIntroducedFor,SimilarRemovalProbabilitiesFor
def go(f):
    r=PipelineInspector.on_pipeline_from_py_file(f).add_check(NoBiasIntroducedFor(["age_group","sex"])).add_check(SimilarRemovalProbabilitiesFor(["age_group","sex"])).execute()
    return r.check_to_check_results
t=time.time()
for c,r in go("ml_pipe.py").items(): print(type(c).__name__,r.status,r.description)
print("sec",round(time.time()-t,2))
# MCAR nulls: five groups, one of them small
hits={"NoBiasIntroducedFor":0,"SimilarRemovalProbabilitiesFor":0};N=40
for s in range(N):
    g=np.random.default_rng(s);n=600
    pd.DataFrame({"age_group":g.choice(list("abcde"),n,p=[.4,.3,.2,.06,.04]),"sex":g.choice(["F","M"],n),"lab":np.where(g.random(n)<.11,np.nan,1.)}).to_csv("null.csv",index=False)
    for c,r in go("ml_null.py").items(): hits[type(c).__name__]+=("FAIL" in str(r.status))
print("false alarms under MCAR of",N,hits)
