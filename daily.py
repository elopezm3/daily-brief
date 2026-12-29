#!/usr/bin/env python3
"""Build index.html: world news, AI, and something to learn. Stdlib only.

python3 daily.py            build and open in the browser
python3 daily.py --no-open  build only
python3 daily.py --test     offline self-check
"""
import json
import re
import ssl
import sys
import webbrowser
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import escape, unescape
from pathlib import Path
from urllib.request import Request, urlopen

STORIES = 5
# Tried in order; the next feed is only used if the one before it fails.
WORLD = [("Kagi News", "https://news.kagi.com/world.xml"),
         ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml")]
AI = [("Kagi News", "https://news.kagi.com/ai.xml"),
      ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed")]
WIKI = "https://en.wikipedia.org/api/rest_v1/feed/featured/{:%Y/%m/%d}"
# python.org's Python on macOS ships without root certificates; use the system's.
MAC_CERTS = Path("/etc/ssl/cert.pem")
TLS = ssl.create_default_context(cafile=MAC_CERTS if MAC_CERTS.exists() else None)
OUT = Path(__file__).resolve().parent / "index.html"


def get(url):
    with urlopen(Request(url, headers={"User-Agent": "daily-brief/1.0"}), timeout=15, context=TLS) as r:
        return r.read()


def plain(markup):
    """First paragraph of some HTML, as plain text."""
    m = re.search(r"<p\b[^>]*>(.*?)</p>", markup, re.S)
    text = re.sub(r"<[^>]+>", " ", m[1] if m else markup)
    return " ".join(unescape(text).split())


def safe(url):
    return url if url.startswith(("https://", "http://")) else "#"


def parse_rss(xml):
    items = []
    for it in ET.fromstring(xml).iter("item"):
        title = plain(it.findtext("title") or "")
        if title:
            items.append((title, safe((it.findtext("link") or "").strip()),
                          plain(it.findtext("description") or "")))
    if not items:
        raise ValueError("feed has no stories")
    return items[:STORIES]


def news(feeds):
    for name, url in feeds:
        try:
            return name, parse_rss(get(url))
        except Exception as e:  # any broken feed: report it, try the next
            print(f"! {name}: {e}", file=sys.stderr)
    return None


def wiki(day):
    try:
        return json.loads(get(WIKI.format(day)))
    except Exception as e:
        print(f"! Wikipedia: {e}", file=sys.stderr)
        return None


def news_html(title, result):
    if not result:
        return f"<section><h2>{title}</h2><p>Couldn't load this today. Try again later.</p></section>"
    source, items = result
    rows = "".join(
        f'<details{" open" if i == 0 else ""}><summary>{escape(t)}</summary>'
        f'<p>{escape(d)}</p><a href="{escape(u)}">Read the full story</a></details>'
        for i, (t, u, d) in enumerate(items))
    return f"<section><h2>{title}</h2>{rows}<small>From {escape(source)}</small></section>"


def wiki_html(d):
    parts = []
    if d and (a := d.get("tfa")):
        url = safe(a["content_urls"]["desktop"]["page"])
        parts.append(f'<h3>{escape(a["titles"]["normalized"])}</h3><p>{escape(a["extract"])}</p>'
                     f'<a href="{escape(url)}">Read the article</a>')
    if d and d.get("dyk"):
        parts.append("<h3>Did you know</h3><ul>" + "".join(
            f'<li>{escape(x["text"].removeprefix("... "))}</li>' for x in d["dyk"][:4]) + "</ul>")
    if d and d.get("onthisday"):
        parts.append("<h3>On this day</h3><ul>" + "".join(
            f'<li><b>{escape(str(x["year"]))}</b> {escape(x["text"])}</li>'
            for x in d["onthisday"][:4]) + "</ul>")
    body = "".join(parts) or "<p>Couldn't load this today. Try again later.</p>"
    return f"<section><h2>Learn something</h2>{body}<small>From Wikipedia, CC BY-SA</small></section>"


def page(day, world, ai, learn):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daily brief</title>
<style>
:root{{color-scheme:light dark;--bg:light-dark(#f7f8f6,#141a18);--ink:light-dark(#1b2421,#e3e9e6);
--dim:light-dark(#586660,#9aa8a2);--line:light-dark(#d3dad6,#2f3a36);--link:light-dark(#0b6b50,#6fcfae)}}
body{{margin:0 auto;max-width:42rem;padding:2.5rem 1rem 4rem;background:var(--bg);color:var(--ink);
font:1.0625rem/1.6 Charter,Georgia,serif;overflow-wrap:break-word}}
h1{{font-size:2.1rem;line-height:1.2;margin:0}}
h2{{font-size:1.4rem;margin:3rem 0 .5rem;padding-bottom:.5rem;border-bottom:2px solid var(--ink)}}
h3{{font-size:1.1rem;margin:1.5rem 0 .25rem}}
details{{border-bottom:1px solid var(--line);padding:.8rem 0}}
summary{{cursor:pointer;font-weight:700;line-height:1.4}}
p{{margin:.5rem 0}} ul{{margin:.5rem 0;padding-left:1.2rem}} li{{margin:.4rem 0}}
a{{color:var(--link)}} small{{display:block;margin-top:.8rem;color:var(--dim)}}
</style></head><body>
<h1>{day:%A}, {day:%B} {day.day}</h1>
<main>{news_html("World", world)}{news_html("AI", ai)}{wiki_html(learn)}</main>
</body></html>
"""


def test():
    xml = ("<rss><channel><item><title>A &lt;b&gt;B&lt;/b&gt; &amp;amp; C</title><link>javascript:x</link>"
           "<description>&lt;p&gt;One&lt;/p&gt;&lt;p&gt;Two&lt;/p&gt;</description></item></channel></rss>")
    assert parse_rss(xml) == [("A B & C", "#", "One")]
    try:
        parse_rss("<rss/>")
        raise SystemExit("empty feed was accepted")
    except ValueError:
        pass
    html = page(date(2026, 1, 2), ("X", [("<script>", "https://a/?q=\"", "d")]), None, None)
    assert "<script>" not in html and "&quot;" in html
    assert html.count("Couldn't load") == 2 and "Friday, January 2" in html
    print("ok")


def main():
    day = date.today()
    with ThreadPoolExecutor() as pool:
        world, ai, learn = pool.submit(news, WORLD), pool.submit(news, AI), pool.submit(wiki, day)
        world, ai, learn = world.result(), ai.result(), learn.result()
    if not (world or ai or learn):
        sys.exit("Nothing loaded; kept the previous page.")
    OUT.write_text(page(day, world, ai, learn), encoding="utf-8")
    print(f"Wrote {OUT}")
    if "--no-open" not in sys.argv:
        webbrowser.open(OUT.as_uri())


if __name__ == "__main__":
    test() if "--test" in sys.argv else main()
