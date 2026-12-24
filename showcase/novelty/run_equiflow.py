import pandas as pd, warnings
from equiflow import EquiFlow
df=pd.read_csv("cohort.csv")
e=EquiFlow(data=df,initial_cohort_label="all",categorical=["age_group","sex"],normal=["age"])
e.add_exclusion(keep=df.lab.notna(),exclusion_reason="missing lab",new_cohort_label="lab")
d2=e._dfs[-1]; e.add_exclusion(keep=d2.age>=30,exclusion_reason="under 30",new_cohort_label="30+")
pd.set_option("display.width",200)
print(e.view_table_flows()); print(e.view_table_characteristics()); print(e.view_table_drifts())
try: e.plot_flows(display_flow_diagram=False); print("plot ok")
except Exception as x: print("PLOT FAIL",type(x).__name__,str(x)[:300])
