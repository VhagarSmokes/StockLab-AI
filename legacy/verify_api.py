"""Exercise the container's read-only prediction endpoints."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import sys
base=sys.argv[1] if len(sys.argv)>1 else "http://127.0.0.1:8001"
def call(path, body=None):
    r=Request(base+path, data=None if body is None else json.dumps(body).encode(),
              headers={"Content-Type":"application/json"})
    with urlopen(r,timeout=45) as response:
        value=json.load(response)
        print(path,response.status,value)
        return value
assert call("/health")["status"]=="ready"
assert call("/summary")["demand"]==132349
p=call("/forecast",{"store":1,"promotion":False,"stock":60})
assert p["day"]==180 and p["forecast_units"]>=0 and 0<=p["stockout_probability"]<=1
s=call("/sentiment",{"review":"Very fresh milk"})
assert s["sentiment"] in ["Positive","Negative","Neutral"]
try:
    call("/forecast",{"store":99})
except HTTPError as e:
    assert e.code==422
    print("Invalid store: 422 as expected")
else:
    raise AssertionError("Expected validation error")
print("All API smoke tests passed.")
