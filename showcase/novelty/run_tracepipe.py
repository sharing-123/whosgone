import tracepipe as tp, pandas as pd
print(pd.__version__)
tp.enable(mode="debug", watch=["age_group"])
df=pd.read_csv("cohort.csv")
a=df.dropna()
b=a[a.age>=30]
c=b.query("sex=='F'")
r=tp.check(c); print(r)
tp.report(c,"tp.html")
