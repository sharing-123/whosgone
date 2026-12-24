import pandas as pd
df = pd.read_csv("cohort.csv")
a = df.dropna()
b = a[a['age'] >= 30]
c = b[b['sex'] == 'F']
