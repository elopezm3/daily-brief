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
        return f"<section class={title.lower()}><h2>{title}</h2><p>Couldn't load this today. Try again later.</p></section>"
    source, items = result
    rows = "".join(
        f'<details{" open" if i == 0 else ""}><summary>{escape(t)}</summary>'
        f'<p>{escape(d)}</p><a href="{escape(u)}">Read the full story</a></details>'
        for i, (t, u, d) in enumerate(items))
    return f"<section class={title.lower()}><h2>{title}</h2>{rows}<small>From {escape(source)}</small></section>"


def wiki_html(d):
    parts = []
    if d and (a := d.get("tfa")):
        url = safe(a["content_urls"]["desktop"]["page"])
        parts.append(f'<div><h3>{escape(a["titles"]["normalized"])}</h3><p>{escape(a["extract"])}</p>'
                     f'<a href="{escape(url)}">Read the article</a></div>')
    if d and d.get("dyk"):
        parts.append("<div><h3>Did you know</h3><ul>" + "".join(
            f'<li>{escape(x["text"].removeprefix("... "))}</li>' for x in d["dyk"][:4]) + "</ul></div>")
    if d and d.get("onthisday"):
        parts.append("<div><h3>On this day</h3><ul>" + "".join(
            f'<li><b>{escape(str(x["year"]))}</b> {escape(x["text"])}</li>'
            for x in d["onthisday"][:4]) + "</ul></div>")
    body = "".join(parts) or "<p>Couldn't load this today. Try again later.</p>"
    return f"<section class=learn><h2>Learn something</h2><div class=topics>{body}</div><small>From Wikipedia, CC BY-SA</small></section>"


def page(day, world, ai, learn):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Daily brief</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@400;600;800&display=swap">
<style>
:root{{color-scheme:light dark;--ink:light-dark(#1b2344,#e8ebfa);--dim:light-dark(#4d5678,#aab2d3);
--link:light-dark(#2340a8,#a9bcff);--line:light-dark(#1b234426,#e8ebfa26);
--sun:light-dark(#ffcd45,#343a69);--date:light-dark(#1b2344,#ffd666);
--world:light-dark(#dfeefb,#17263b);--ai:light-dark(#e9e2f9,#241f3d);--learn:light-dark(#ffffff,#141829)}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--learn);color:var(--ink);overflow-wrap:break-word;
font:1.0625rem/1.6 "Bricolage Grotesque",system-ui,sans-serif}}
header{{background:var(--sun);color:var(--date);text-align:center;padding:3rem 1.25rem}}
h1{{font-size:clamp(2.2rem,7vw,4.5rem);font-weight:800;line-height:1.05;letter-spacing:-.03em;margin:0;text-wrap:balance}}
main{{display:grid}}
section{{padding:2.5rem 1.25rem 3rem}}
section>*{{max-width:36rem;margin-inline:auto}}
.world{{background:var(--world)}} .ai{{background:var(--ai)}}
h2{{font-size:2rem;font-weight:800;line-height:1.1;letter-spacing:-.02em;margin-block:0 1rem}}
h3{{font-size:1.25rem;line-height:1.3;margin:0 0 .5rem}}
details{{border-top:1px solid var(--line)}}
summary{{cursor:pointer;padding:.9rem 0;font-size:1.125rem;font-weight:600;line-height:1.35;list-style:none;
display:flex;justify-content:space-between;gap:1rem}}
summary::-webkit-details-marker{{display:none}}
summary::after{{content:"+";font-size:1.5rem;font-weight:400;line-height:1;color:var(--dim)}}
details[open]>summary::after{{content:"\\2212"}}
summary:hover{{color:var(--link)}}
:focus-visible{{outline:3px solid var(--link);outline-offset:3px}}
details>a{{display:inline-block;margin-bottom:1.25rem}}
p{{margin:0 0 .75rem}} ul{{margin:0;padding-left:1.2rem}} li{{margin:0 0 .6rem}}
a{{color:var(--link)}} small{{display:block;margin-top:1.5rem;color:var(--dim);font-size:.9rem}}
.topics{{display:grid;gap:2.5rem}}
@media(min-width:60rem){{
main{{grid-template-columns:1fr 1fr}} section{{padding:3.5rem 3rem 4rem}}
.learn{{grid-column:1/-1}} .learn>*{{max-width:76rem}} .topics{{grid-template-columns:repeat(3,1fr);gap:3.5rem}}}}
</style></head><body>
<header><h1>{day:%A}, {day:%B} {day.day}</h1></header>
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
