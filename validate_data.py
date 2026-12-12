import json
from pathlib import Path

path = Path("data/articles.json")
articles = json.loads(path.read_text(encoding="utf-8"))

print("Total articles:", len(articles))
print("Duplicate URLs:", len(articles) - len(set(a["url"] for a in articles)))
print("Empty titles:", sum(not a.get("title") for a in articles))
print("Empty content:", sum(not a.get("content", "").strip() for a in articles))
print("Articles with headings:", sum(bool(a.get("headings")) for a in articles))
print("Articles with images:", sum(bool(a.get("images")) for a in articles))
print("JSON file size (MB):", round(path.stat().st_size / (1024 * 1024), 2))

print("\nSample article:")
print("Title:", articles[0]["title"])
print("URL:", articles[0]["url"])
print("Content preview:", articles[0]["content"][:300])