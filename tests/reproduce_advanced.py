"""Compare regenerated advanced evidence with committed aggregate evidence."""
import json
import math
from pathlib import Path

expected=json.loads(Path("examples/advanced/realdata.json").read_text())
actual=json.loads(Path("runtime/advanced/realdata.json").read_text())

def check(a,b,path="root"):
    if isinstance(a,dict):
        assert a.keys()==b.keys(),path
        for k,v in a.items():
            check(v,b[k],f"{path}.{k}")
    elif isinstance(a,list):
        assert len(a)==len(b),path
        for i,(x,y) in enumerate(zip(a,b)):
            check(x,y,f"{path}[{i}]")
    elif isinstance(a,float):
        assert isinstance(b,(float,int)) and math.isclose(a,b,rel_tol=1e-5,abs_tol=1e-5),(path,a,b)
    else:
        assert a==b,(path,a,b)

check(expected,actual)
print("Advanced evidence reproduced within 1e-5 tolerance; decisions match exactly.")
