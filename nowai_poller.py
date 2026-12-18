import os
import sys
import json
import time
import base64
import subprocess
import urllib.request
import urllib.error
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
os.chdir(BASE_DIR)

def load_env(path=".env"):
    env_file = BASE_DIR / path
    if not env_file.exists():
        return
    with open(env_file) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()

load_env()

def fetch_collective_pulse():
    headlines = []
    try:
        hn_url = "https://https://algolia.com/api/v1/search?tags=front_page&hitsPerPage=10"
        req = urllib.request.Request(hn_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            hits = json.loads(resp.read().decode()).get("hits", [])
            for item in hits:
                title = item.get("title", "")
                if title:
                    headlines.append(f"[Global Pulse] {title}")
    except Exception as e:
        print("HN warning:", e)

    try:
        fng_url = "https://api.alternative.me/fng/?limit=1"
        req = urllib.request.Request(fng_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            fng = json.loads(resp.read().decode())["data"][0]
            headlines.append(f"[Market Index] {fng['value_classification']} ({fng['value']}/100)")
    except Exception as e:
        print("FNG warning:", e)

    return headlines

def dream_new_world(headlines, genesis_mood="Cautious Optimism"):
    or_key = os.getenv("OPENROUTER_API_KEY", "")
    prompt = (
        "You are an autonomous AI artist creating the daily cover art for a living NFT called 'Now' ($iNOW).\n"
        f"This token's permanent Genesis Mood is: {genesis_mood}.\n"
        "Read today's collective headlines below, sense the emotional undercurrent of the world right now, "
        "and invent a completely fresh, unanchored visual scene (no repetitive templates or text in the image).\n"
        "Respond ONLY with valid JSON: "
        '{"mood": "Two Word Mood", "score": 65, "image_prompt": "Detailed painterly prompt for image generator"}\n\n'
        "Today's Pulse:\n" + "\n- ".join(headlines[:10])
    )
    payload = json.dumps({
        "model": os.getenv("LLM_MODEL", "deepseek/deepseek-chat"),
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}
    }).encode()

    chat_url = "https://openrouter.ai/api/v1/chat/completions"
    req = urllib.request.Request(
        chat_url,
        data=payload,
        headers={"Authorization": f"Bearer {or_key}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode())
        return json.loads(res["choices"][0]["message"]["content"])

def paint_image(image_prompt, output_path="images/1.jpg"):
    or_key = os.getenv("OPENROUTER_API_KEY", "")
    model_id = os.getenv("IMAGE_MODEL", "bytedance-seed/seedream-5-0-flash")
    payload = json.dumps({
        "model": model_id,
        "prompt": image_prompt,
        "response_format": "url"
    }).encode()

    img_api_url = "https://openrouter.ai/api/v1/images"
    req = urllib.request.Request(
        img_api_url,
        data=payload,
        headers={"Authorization": f"Bearer {or_key}", "Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            res = json.loads(resp.read().decode())
            item = res["data"][0]
            if item.get("url"):
                with urllib.request.urlopen(item["url"], timeout=30) as img_resp:
                    img_bytes = img_resp.read()
            elif item.get("b64_json"):
                img_bytes = base64.b64decode(item["b64_json"])
            else:
                raise ValueError(f"No image data returned: {res}")
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"OpenRouter HTTP {e.code} for model '{model_id}': {err_body}") from e

    with open(BASE_DIR / output_path, "wb") as f:
        f.write(img_bytes)

def run_daily_cycle(push_to_github=False):
    now_ts = int(time.time())
    print("1. Reading live global & market sentiment...")
    pulse = fetch_collective_pulse()
    print(f"   Gathered {len(pulse)} signals.")

    print("2. Asking AI to interpret today's mood...")
    vision = dream_new_world(pulse)
    print(f"   Mood: {vision['mood']} (Score: {vision['score']})")
    print(f"   Art Prompt: {vision['image_prompt']}")

    print("3. Painting new cover art to images/1.jpg...")
    paint_image(vision["image_prompt"], "images/1.jpg")

    print("4. Updating metadata/1.json...")
    meta_path = BASE_DIR / "metadata" / "1.json"
    with open(meta_path, "r") as f:
        meta = json.load(f)

    meta["image"] = f"https://github.io{now_ts}"
    for attr in meta["attributes"]:
        if attr["trait_type"] == "Current 24h Mood":
            attr["value"] = vision["mood"]
        elif attr["trait_type"] == "Cycle Day":
            attr["value"] = int(attr["value"]) + 1

    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)

    print("5. Syncing Day & Mood title into index.html...")
    subprocess.run(
        ["python3", "/home/peter/Desktop/nowai/sync_html_title.py"],
        check=True
    )

    if push_to_github:
        subprocess.run(["git", "add", "metadata/1.json", "images/1.jpg", "index.html"], check=True)
        subprocess.run(["git", "commit", "-m", "24h cycle update", "--quiet"], check=True)
        subprocess.run(["git", "push", "--quiet"], check=True)
        print("Done! Pushed live to GitHub.")
    else:
        print("Done! Saved locally (run with --push when ready to upload to GitHub).")

if __name__ == "__main__":
    run_daily_cycle(push_to_github=("--push" in sys.argv))

