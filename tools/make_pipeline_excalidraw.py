"""Draw the pipeline as an Excalidraw file: docs/figures/pipeline.excalidraw.

    .venv\\Scripts\\python.exe tools\\make_pipeline_excalidraw.py

Open the output at https://excalidraw.com (File > Open, or drag the file in).
"""
import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "figures" / "pipeline.excalidraw"
random.seed(4)
elements = []
NL = "\n"

COL = {
    "source": ("#495057", "#e9ecef"),
    "bronze": ("#9c4221", "#ffe8cc"),
    "silver": ("#364fc7", "#dbe4ff"),
    "gold": ("#8f6b00", "#fff3bf"),
    "manual": ("#862e9c", "#f3d9fa"),
    "out": ("#2b8a3e", "#d3f9d8"),
}


def _base(kind, x, y, w, h, **kw):
    e = {"id": f"e{len(elements)}_{random.randint(0, 10**6)}", "type": kind, "x": x, "y": y, "width": w, "height": h,
         "angle": 0, "strokeColor": "#1e1e1e", "backgroundColor": "transparent", "fillStyle": "solid",
         "strokeWidth": 2, "strokeStyle": "solid", "roughness": 1, "opacity": 100, "groupIds": [], "frameId": None,
         "roundness": None, "seed": random.randint(1, 2**31), "version": 1, "versionNonce": random.randint(1, 2**31),
         "isDeleted": False, "boundElements": [], "updated": 1764700000000, "link": None, "locked": False}
    e.update(kw)
    elements.append(e)
    return e


def text(x, y, s, size=16, w=None, color="#1e1e1e", align="left", container=None):
    lines = s.split(NL)
    w = w or max(len(line) for line in lines) * size * 0.55
    h = len(lines) * size * 1.25
    return _base("text", x, y, w, h, strokeColor=color, text=s, originalText=s, fontSize=size, fontFamily=2,
                 textAlign=align, verticalAlign="middle", containerId=container, lineHeight=1.25, autoResize=True)


def box(x, y, w, h, title, body_lines, style, dashed=False):
    stroke, fill = COL[style]
    r = _base("rectangle", x, y, w, h, strokeColor=stroke, backgroundColor=fill, roundness={"type": 3},
              strokeStyle="dashed" if dashed else "solid")
    s = NL.join([title, *body_lines])
    n = len(body_lines) + 1
    t = text(x + 8, y + (h - n * 15 * 1.25) / 2, s, size=15, w=w - 16, align="center", container=r["id"])
    r["boundElements"].append({"id": t["id"], "type": "text"})
    return r


def arrow(a, b, label=None, dashed=False, color="#1e1e1e", side=("r", "l")):
    def anchor(e, s):
        cx, cy = e["x"] + e["width"] / 2, e["y"] + e["height"] / 2
        return {"r": (e["x"] + e["width"], cy), "l": (e["x"], cy), "t": (cx, e["y"]),
                "b": (cx, e["y"] + e["height"])}[s]
    (x1, y1), (x2, y2) = anchor(a, side[0]), anchor(b, side[1])
    ar = _base("arrow", x1, y1, x2 - x1, y2 - y1, strokeColor=color, roundness={"type": 2},
               strokeStyle="dashed" if dashed else "solid", points=[[0, 0], [x2 - x1, y2 - y1]],
               lastCommittedPoint=None, startBinding={"elementId": a["id"], "focus": 0, "gap": 4},
               endBinding={"elementId": b["id"], "focus": 0, "gap": 4}, startArrowhead=None, endArrowhead="arrow",
               elbowed=False)
    a["boundElements"].append({"id": ar["id"], "type": "arrow"})
    b["boundElements"].append({"id": ar["id"], "type": "arrow"})
    if label:
        text((x1 + x2) / 2 - len(label) * 3.3, (y1 + y2) / 2 - 22, label, size=12, color=color)
    return ar


# frame: the Prefect flow
_base("rectangle", 250, 70, 1540, 720, strokeColor="#868e96", strokeStyle="dashed", strokeWidth=1,
      roundness={"type": 3})
text(265, 80, "Prefect flow: flows/pipeline.py. Each step skips work whose output already exists.", size=16,
     color="#495057")
text(20, 20, "CCTV taxi pipeline: raw images and web sources to analysis-ready tables", size=24)

for x, name, style in [(20, "Sources", "source"), (290, "Bronze", "bronze"), (590, "Silver", "silver"),
                       (1500, "Gold", "gold"), (1820, "Uses", "out")]:
    text(x, 112, name, size=20, color=COL[style][0])

W, H = 270, 92
src_img = box(20, 160, 220, 100, "Course images", ["100 cameras, 61,319 JPGs", "25 to 31 Aug 2026"], "source")
s1 = box(280, 160, W, H, "1. bronze_images", ["decode check, strip HTML tail,", "pixel hash, brightness"], "bronze")
s3 = box(580, 160, W, H, "3. silver_frames", ["time, sun angle, flags: blank,", "frozen, test card, corrupt"],
         "silver")
s4 = box(880, 160, W, H, "4. silver_detections", ["YOLO26m on GPU, boxes >= 0.10,", "one file per camera"],
         "silver")
s5 = box(880, 300, W, H, "5. taxi_scores", ["crop classifier scores every", "car, bus and truck box"], "silver")
s6 = box(1180, 300, W, H, "6. silver_boxes_enriched", ["merge duplicates, car rule,", "taxi flag, static flag"],
         "silver")

src_web = box(20, 470, 220, 170, "Web sources",
              ["Namtang GTFS (rail, bus)", "BMA rain gauges (scraped)", "Overture places", "OSM roads"], "source")
s2 = box(280, 510, W, H, "2. bronze_sources", ["fetch once, keep raw", "responses unchanged"], "bronze")
s7 = box(580, 505, W, 112, "7. silver_context",
         ["per camera: station distance, band,", "rain gauge, places, road", "per frame: rain, dry flag"], "silver")

s8 = box(1490, 330, 260, 190, "8. gold",
         ["frame_counts", "camera_hour", "camera_summary", "data_quality", "all in cctv.duckdb"], "gold")

lab = box(880, 650, 300, 110, "Manual step: train classifier",
          ["1,600 crops, Gemini 4 Neon labels,", "192 human labels (blind check 88.8%)", "F1 0.86 on unseen sites"],
          "manual", dashed=True)

dash = box(1820, 260, 210, 80, "Dashboard", ["reads cctv.duckdb"], "out")
ds = box(1820, 385, 210, 80, "Data science", ["near vs far, confounders"], "out")
thesis = box(1820, 510, 210, 80, "THESIS.md", ["near 12.9%, far 10.7%"], "out")

arrow(src_img, s1)
arrow(s1, s3)
arrow(s3, s4)
arrow(s4, s5, side=("b", "t"))
arrow(s5, s6)
arrow(s3, s6, side=("b", "t"), dashed=True, color="#868e96", label="validity, daylight")
arrow(src_web, s2)
arrow(s2, s7)
arrow(s3, s7, side=("b", "t"), dashed=True, color="#868e96", label="frame times")
arrow(s6, s8)
arrow(s7, s8)
arrow(lab, s5, side=("t", "b"), dashed=True, color=COL["manual"][0], label="model, threshold 0.63")
arrow(s8, dash)
arrow(s8, ds)
arrow(s8, thesis)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"type": "excalidraw", "version": 2, "source": "https://excalidraw.com",
                           "elements": elements, "appState": {"viewBackgroundColor": "#ffffff", "gridSize": None},
                           "files": {}}, indent=1), encoding="utf-8")
print(f"{len(elements)} elements -> {OUT}")

# an editable copy for the browser: the full Excalidraw editor with this scene loaded
EDITOR = OUT.with_name("pipeline_editor.html")
EDITOR.write_text("""<!doctype html>
<html><head><meta charset="utf-8"><title>CCTV taxi pipeline</title>
<script>window.EXCALIDRAW_ASSET_PATH = "https://cdn.jsdelivr.net/npm/@excalidraw/excalidraw@0.17.6/dist/";</script>
<script src="https://cdn.jsdelivr.net/npm/react@18.2.0/umd/react.production.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/react-dom@18.2.0/umd/react-dom.production.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@excalidraw/excalidraw@0.17.6/dist/excalidraw.production.min.js"></script>
<style>html, body, #app { margin: 0; height: 100%; }</style>
</head><body><div id="app"></div>
<script>
const scene = """ + json.dumps({"elements": elements}) + """;
ReactDOM.createRoot(document.getElementById("app")).render(
  React.createElement(ExcalidrawLib.Excalidraw, {
    initialData: { elements: scene.elements, appState: { viewBackgroundColor: "#ffffff" } },
    excalidrawAPI: (api) => setTimeout(() => api.scrollToContent(undefined, { fitToViewport: true, viewportZoomFactor: 0.95 }), 300),
  })
);
</script></body></html>
""", encoding="utf-8")
print(f"editor -> {EDITOR}")
