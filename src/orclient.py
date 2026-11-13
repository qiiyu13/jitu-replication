"""Cached OpenRouter client for the decisions and chat endpoints."""
import hashlib, json, os, sqlite3, threading, time, urllib.request, urllib.error

KEY = open(os.path.expanduser("~/.config/jitu/openrouter.key")).read().strip()
BASE = "https://openrouter.ai/api"
HERE = os.path.dirname(os.path.abspath(__file__))
_lock = threading.Lock()
_db = sqlite3.connect(os.path.join(HERE, "..", "results", "cache.sqlite"), check_same_thread=False)
_db.execute("create table if not exists c(k text primary key, v text)")
_db.commit()


def _post(path, body, timeout=120):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), {
        "Authorization": "Bearer " + KEY, "Content-Type": "application/json",
        "X-Title": "jitu-research"})
    t = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.load(r)
    return data, time.time() - t


def call(path, body, retries=4):
    """POST with a persistent cache. Returns {'resp':..., 'latency':...} or {'error':...}."""
    k = hashlib.sha256((path + json.dumps(body, sort_keys=True)).encode()).hexdigest()
    with _lock:
        row = _db.execute("select v from c where k=?", (k,)).fetchone()
    if row:
        return json.loads(row[0])
    err = None
    for i in range(retries):
        try:
            data, lat = _post(path, body)
            if "error" in data:
                err = data["error"]; time.sleep(2 ** i); continue
            out = {"resp": data, "latency": lat}
            with _lock:
                _db.execute("insert or replace into c values(?,?)", (k, json.dumps(out)))
                _db.commit()
            return out
        except urllib.error.HTTPError as e:
            err = f"{e.code} {e.read()[:300].decode('utf8', 'replace')}"
            if e.code in (400, 401, 402, 403, 404):
                break
            time.sleep(2 ** i)
        except Exception as e:
            err = repr(e); time.sleep(2 ** i)
    return {"error": err}


def spent():
    r = urllib.request.Request("https://openrouter.ai/api/v1/key", headers={"Authorization": "Bearer " + KEY})
    return json.load(urllib.request.urlopen(r, timeout=30))["data"]["usage"]
