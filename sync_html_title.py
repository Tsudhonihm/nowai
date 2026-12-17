import json
import re
from pathlib import Path

repo_dir = Path(__file__).resolve().parent
meta_path = repo_dir / "metadata" / "1.json"
html_path = repo_dir / "index.html"

data = json.loads(meta_path.read_text(encoding="utf-8"))
attrs = data.get("attributes", [])

day_val = next((a["value"] for a in attrs if "day" in a.get("trait_type", "").lower()), "")
mood_val = next((a["value"] for a in attrs if "current" in a.get("trait_type", "").lower() and "mood" in a.get("trait_type", "").lower()), "")
base_name = data.get("name", "Now #1")

dynamic_title = f"{base_name} — Day {day_val} · {mood_val}".strip(" ·")
og_title = f"$iNOW | {dynamic_title}"

html = html_path.read_text(encoding="utf-8")

# 1. Replace visible <h1> fallback title so it never flashes an old Day
html = re.sub(
    r'<h1 id="art-title">.*?</h1>',
    f'<h1 id="art-title">{dynamic_title}</h1>',
    html,
    count=1
)

# 2. Replace Open Graph & Twitter card titles for fresh X link previews
html = re.sub(
    r'<meta property="og:title" content=".*?" />',
    f'<meta property="og:title" content="{og_title}" />',
    html,
    count=1
)
html = re.sub(
    r'<meta name="twitter:title" content=".*?" />',
    f'<meta name="twitter:title" content="{og_title}" />',
    html,
    count=1
)

html_path.write_text(html, encoding="utf-8")
print(f"Synced index.html -> {dynamic_title}")
