"""Generate a reproducible allocation chart and CSV from the SD benchmark."""
from pathlib import Path
import csv,statistics,json
root=Path(__file__).parent
records=json.loads((root/"images.json").read_text())
with (root/"images.csv").open("w",newline="") as out:
    writer=csv.DictWriter(out,fieldnames=[k for k in records[0] if k!="phases"],extrasaction="ignore")
    writer.writeheader()
    writer.writerows(records)
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 278" font-family="Segoe UI, sans-serif" fill="#e6f1fb">',
     '<rect width="860" height="278" fill="#101824" rx="16"/>',
     '<text x="24" y="40" font-size="22" font-weight="bold">SD 1.5 • peak allocated GPU tensors</text>',
     '<text x="24" y="67" font-size="15">RTX 3060 Laptop • 384 × 384 • median of three trials after warm-up</text>']
for i,(policy,title) in enumerate([("resident","Resident"),("offload","Model offload"),("sequential","Sequential")]):
    rows=[r for r in records if r["policy"]==policy and not r["warmup"]]
    gpu=statistics.median(r["peak_allocated_MiB"] for r in rows)
    seconds=statistics.median(r["wall_s"] for r in rows)
    y=100+58*i
    svg.extend([f'<text x="24" y="{y+18}" font-size="17">{title}</text>',
                f'<rect x="162" y="{y}" width="{gpu*.15}" height="24" rx="4" fill="{["#8bb4cd","#5bd7ec","#68e6c3"][i]}"/>',
                f'<text x="640" y="{y+18}" font-size="16">{gpu} MiB  /  {seconds:.2f} s</text>'])
(root/"allocation.svg").write_text("\n".join(svg+["</svg>"]),encoding="utf8")
