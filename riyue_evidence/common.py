import hashlib
import json


class Denied(ValueError): pass

def digest(obj):
 return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def require(ok,msg):
    if not ok:raise Denied(msg)
