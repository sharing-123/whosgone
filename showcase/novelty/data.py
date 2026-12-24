import numpy as np, pandas as pd
r=np.random.default_rng(7);n=5000
age=r.normal(55,17,n).clip(18,95).round()
g=np.where(age>=75,'75+',np.where(age>=50,'50-74','<50'))
sex=r.choice(['F','M'],n)
lab=r.normal(5,1,n)+(age-55)*.02
lab[r.random(n)<np.where(age>=75,.38,.065)]=np.nan
pd.DataFrame(dict(id=range(n),age=age,age_group=g,sex=sex,lab=lab,site=r.choice(list('ABC'),n))).to_csv('cohort.csv',index=False)
