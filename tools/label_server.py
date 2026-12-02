"""Local labelling page for taxi crops (D1). Standard library only.

    .venv\\Scripts\\python.exe tools\\label_server.py        then open http://127.0.0.1:8765

Each page shows 24 crops. Every crop starts as "car". Click a crop to cycle its label:
    car -> taxi -> other vehicle -> not a vehicle -> unsure -> car
Press Enter (or the button) to save the page and load the next unlabelled one. "Back" reopens the
previous page so you can fix mistakes. Labels go to reference/taxi_labels.csv after every page.
"""
import csv
import json
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cctv import config  # noqa: E402

CROPS = config.DATA / "labels" / "crops"
CANDIDATES = config.DATA / "labels" / "candidates.csv"
LABELS = config.REFERENCE / "taxi_labels.csv"
PAGE = 24
VALID = {"car", "taxi", "other", "bad", "unsure"}


ONLY = None  # optional list of crop ids (review sample), set with --ids FILE


def load_candidates():
    with open(CANDIDATES, encoding="utf-8") as f:
        ids = [r["crop_id"] for r in csv.DictReader(f) if (CROPS / f"{r['crop_id']}.jpg").exists()]
    return [i for i in ONLY if i in set(ids)] if ONLY else ids


def load_labels():
    if not LABELS.exists():
        return {}
    with open(LABELS, encoding="utf-8") as f:
        return {r["crop_id"]: r for r in csv.DictReader(f)}


def save_labels(labels):
    tmp = LABELS.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["crop_id", "label", "labeled_at"])
        w.writeheader()
        for k in sorted(labels):
            w.writerow(labels[k])
    tmp.replace(LABELS)


HTML = """<!doctype html><html><head><meta charset="utf-8"><title>Taxi labels</title><style>
:root{--bg:#111;--fg:#eee;--mut:#999}
body{background:var(--bg);color:var(--fg);font:14px system-ui,sans-serif;margin:16px}
header{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-bottom:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:10px}
.t{position:relative;border:4px solid #555;border-radius:8px;cursor:pointer;background:#000;user-select:none}
.t img{display:block;width:100%;height:200px;object-fit:contain}
.t span{position:absolute;left:6px;top:6px;padding:2px 8px;border-radius:4px;font-weight:600;background:#000a}
.car{border-color:#555}.taxi{border-color:#e5007e}.other{border-color:#1e88e5}.bad{border-color:#777;opacity:.55}.unsure{border-color:#f5a623}
.taxi span{background:#e5007e}.other span{background:#1e88e5}.unsure span{background:#f5a623;color:#000}
button{font:inherit;padding:8px 16px;border-radius:6px;border:0;background:#2e7d32;color:#fff;cursor:pointer}
button.sec{background:#444}.k{color:var(--mut)}
</style></head><body>
<header><b id="prog"></b><button id="save">Save page &amp; next (Enter)</button><button class="sec" id="back">Back</button>
<span class="k">Click a crop to cycle: car → taxi → other vehicle → not a vehicle → unsure. Shift-click goes backwards.
Taxi = metered taxi of any colour (pink, green-yellow, blue, red-blue, orange...), with or without a roof sign.</span></header>
<div class="grid" id="g"></div>
<script>
const ORDER=["car","taxi","other","bad","unsure"], NAME={car:"car",taxi:"TAXI",other:"other vehicle",bad:"not a vehicle",unsure:"unsure"};
let page=null, hist=[], shownAt=Date.now();
async function load(offset){
  const r=await fetch(offset===undefined?"/api/page":"/api/page?offset="+offset); page=await r.json(); render();
}
function render(){
  shownAt=Date.now();
  document.getElementById("prog").textContent=`${page.done} / ${page.total} labelled  (taxi ${page.taxis})`;
  const g=document.getElementById("g"); g.innerHTML="";
  page.items.forEach(it=>{
    const d=document.createElement("div"); d.className="t "+it.label;
    d.innerHTML=`<img src="/crops/${it.crop_id}.jpg"><span>${NAME[it.label]}</span>`;
    d.onclick=e=>{const i=ORDER.indexOf(it.label); it.label=ORDER[(i+(e.shiftKey?ORDER.length-1:1))%ORDER.length];
      d.className="t "+it.label; d.querySelector("span").textContent=NAME[it.label];};
    g.appendChild(d);
  });
  if(!page.items.length) g.innerHTML="<p>All crops labelled. Thank you!</p>";
}
async function save(){
  if(!page.items.length) return;
  if(page.items.every(i=>i.label==="car") && (Date.now()-shownAt)<20000 &&
     !confirm("Every crop on this page is still 'car' and it has been open under 20 seconds. Save anyway?")) return;
  await fetch("/api/save",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify(page.items.map(i=>({crop_id:i.crop_id,label:i.label})))});
  hist.push(page.offset); load();
}
document.getElementById("save").onclick=save;
document.getElementById("back").onclick=()=>{if(hist.length) load(hist.pop());};
document.addEventListener("keydown",e=>{if(e.key==="Enter") save();});
load();
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self.send(200, HTML.encode(), "text/html; charset=utf-8")
        if u.path.startswith("/crops/"):
            p = CROPS / Path(u.path).name
            if p.exists():
                return self.send(200, p.read_bytes(), "image/jpeg")
            return self.send(404, b"", "text/plain")
        if u.path == "/api/page":
            ids, labels = load_candidates(), load_labels()
            q = parse_qs(u.query)
            if "offset" in q:
                off = int(q["offset"][0])
            else:
                off = next((i for i, c in enumerate(ids) if c not in labels), len(ids))
                off -= off % PAGE
            items = [{"crop_id": c, "label": labels.get(c, {}).get("label", "car")} for c in ids[off:off + PAGE]]
            if "offset" not in q:
                items = [it for it in items if it["crop_id"] not in labels] or items
            body = {"offset": off, "items": items, "total": len(ids),
                    "done": sum(c in labels for c in ids),
                    "taxis": sum(v["label"] == "taxi" for v in labels.values())}
            return self.send(200, json.dumps(body).encode(), "application/json")
        self.send(404, b"", "text/plain")

    def do_POST(self):
        if urlparse(self.path).path != "/api/save":
            return self.send(404, b"", "text/plain")
        items = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        labels = load_labels()
        now = datetime.now().isoformat(timespec="seconds")
        for it in items:
            if it.get("label") in VALID:
                labels[it["crop_id"]] = {"crop_id": it["crop_id"], "label": it["label"], "labeled_at": now}
        save_labels(labels)
        self.send(200, b"{}", "application/json")


if __name__ == "__main__":
    if "--ids" in sys.argv:
        with open(sys.argv[sys.argv.index("--ids") + 1], encoding="utf-8") as f:
            ONLY = [r["crop_id"] for r in csv.DictReader(f)]
        print(f"review mode: {len(ONLY)} crops")
    srv = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("labelling page: http://127.0.0.1:8765")
    srv.serve_forever()
