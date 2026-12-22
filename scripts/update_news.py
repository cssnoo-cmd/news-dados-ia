#!/usr/bin/env python3
"""Busca notícias diárias de farma, IA e BI/dados via RSS do Google News
e grava data/news.json para o app Skills BI Farma."""
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

QUERIES = [
    ("Farma", "indústria farmacêutica Brasil inteligência de mercado"),
    ("Farma", "mercado farmacêutico IQVIA Close-Up Veeva"),
    ("IA", "inteligência artificial aplicada a dados business intelligence"),
    ("IA", "agentes de IA analytics empresas"),
    ("BI & Dados", "Power BI novidades Microsoft"),
    ("BI & Dados", "Databricks novidades dados"),
    ("BI & Dados", "SQL analytics engenharia de dados tendências"),
]
MAX_PER_QUERY = 6
MAX_ITEMS = 40


def fetch_rss(query: str):
    q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 SkillsBIFarma/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return ET.fromstring(resp.read())


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def main() -> None:
    items, seen = [], set()
    for category, query in QUERIES:
        try:
            root = fetch_rss(query)
        except Exception as exc:  # uma fonte falhar não derruba a atualização
            print(f"Falha em {query!r}: {exc}")
            continue
        count = 0
        for item in root.iter("item"):
            if count >= MAX_PER_QUERY:
                break
            title = clean(item.findtext("title", ""))
            link = clean(item.findtext("link", ""))
            if not title or not link or title.lower() in seen:
                continue
            seen.add(title.lower())
            source_el = item.find("source")
            source = clean(source_el.text if source_el is not None else "")
            if source and title.endswith(" - " + source):
                title = title[: -(len(source) + 3)].strip()
            summary = clean(item.findtext("description", ""))
            if summary.lower().startswith(title.lower()[:40]):
                summary = ""
            items.append({
                "category": category,
                "title": title,
                "summary": summary[:280],
                "url": link,
                "source": source,
                "published": clean(item.findtext("pubDate", ""))[:25],
            })
            count += 1
    items = items[:MAX_ITEMS]
    now = datetime.now(timezone(timedelta(hours=-3)))
    payload = {"updated_at": now.strftime("%d/%m/%Y às %H:%M"), "items": items}
    out = Path(__file__).resolve().parent.parent / "data" / "news.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(items)} notícias gravadas em {out}")


if __name__ == "__main__":
    main()
