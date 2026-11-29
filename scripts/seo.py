"""Search-engine upkeep for the website (docs/): run by scripts/sync-docs.py after the standings.

- index.html: the runtime count in the title, description and social cards; FAQPage data from the FAQ.
- news.html: its own description and social cards, Blog data with every post, an RSS link.
- feed.xml: RSS of the News posts.  sitemap.xml: every page, with the day it last changed.
"""
import html, json, pathlib, re, subprocess

root = pathlib.Path(__file__).resolve().parent.parent
site = "https://designwithtommy.github.io/i95-GTA6-PC-Launcher/"
docs = root / "docs"


def head_set(h, tags):
    """Replaces the <!--seo:start-->...<!--seo:end--> block in <head>, or adds it before </head>."""
    block = "<!--seo:start-->\n" + "\n".join(tags) + "\n<!--seo:end-->"
    if "<!--seo:start-->" in h:
        return re.sub(r"<!--seo:start-->.*?<!--seo:end-->", lambda m: block, h, count=1, flags=re.S)
    return h.replace("</head>", block + "\n</head>", 1)


def strip_meta(h, names):
    for n in names:
        h = re.sub(rf'<meta (?:name|property)="{re.escape(n)}"[^>]*>\n?', "", h)
    return h


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "</script>"


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


SOCIAL = ["og:type", "og:title", "og:description", "og:url", "og:image", "og:site_name", "twitter:card",
          "twitter:title", "twitter:description", "twitter:image", "theme-color", "description"]
img = "https://raw.githubusercontent.com/DesignWithTommy/i95-GTA6-PC-Launcher/main/assets/picker.png"

# index.html
ix = docs / "index.html"
h = ix.read_text(encoding="utf-8")
n = re.search(r'<span id="count">(\d+)</span>', h)
n = n.group(1) if n else "100"
title = f"GTA 6 PC: all {n} GTA VI PC ports ranked, in one free launcher | i95"
# Builds whose author or tracker reports 20 fps or more (the highest fps figure
# in STANDINGS.md's report column), best ranked first: named in the description,
# keywords and an ItemList, so searches for a build's name find the page.
fast = []
for l in (root / "STANDINGS.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"^\| (\d+) \| [\d.]+ \| \[([^\]]+)\]\((https://github\.com/[^)]+)\) \| [^|]* \| ([^|]*)\|", l)
    if not m:
        continue
    nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)(?=(?:\s*(?:to|-|–)\s*\d+(?:\.\d+)?)*\s*fps)", re.sub(r"menus at \d+(?:\.\d+)? fps|\d+(?:\.\d+)? fps in the menus", "", m.group(4)))]  # menu frame rates are not play
    if nums and max(nums) >= 20:
        fast.append((int(m.group(1)), m.group(2), m.group(3), max(nums)))
fast.sort()
desc = (f"Every GTA VI (GTA 6) PC port in one free, open-source Windows launcher: {n} Xbox Series runtimes such as "
        "VIctory-NVIDIA, Vilocity and Vice-Tay, built from source, ranked by fps, with author reports. No game files, not playable yet."
        + (f" At 20 fps or more: {', '.join(f[1] for f in fast)}." if fast else ""))
h = re.sub(r"<title>[^<]*</title>", f"<title>{html.escape(title)}</title>", h, count=1)
h = strip_meta(h, SOCIAL)
faq = [{"@type": "Question", "name": text(q), "acceptedAnswer": {"@type": "Answer", "text": text(a)}}
       for q, a in re.findall(r"<details><summary>(.*?)</summary><p>(.*?)</p></details>", h, re.S)]
h = head_set(h, [
    f'<meta name="description" content="{html.escape(desc)}">',
    '<meta name="theme-color" content="#0b0b10">',
    '<meta property="og:type" content="website">', '<meta property="og:site_name" content="i95">',
    f'<meta property="og:title" content="{html.escape(title)}">',
    f'<meta property="og:description" content="{html.escape(desc)}">',
    f'<meta property="og:url" content="{site}">', f'<meta property="og:image" content="{img}">',
    '<meta name="twitter:card" content="summary_large_image">',
    f'<meta name="twitter:title" content="{html.escape(title)}">',
    f'<meta name="twitter:description" content="{html.escape(desc)}">', f'<meta name="twitter:image" content="{img}">',
    f'<link rel="alternate" type="application/rss+xml" title="i95 News" href="{site}feed.xml">',
    ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq}) if faq else "",
    f'<meta name="keywords" content="{html.escape(", ".join(["GTA 6 PC", "GTA VI PC port", "GTA 6 PC fps"] + [f[1] for f in fast]))}">',
    ld({"@context": "https://schema.org", "@type": "ItemList", "name": "GTA VI PC ports at 20 fps or more",
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"{f[1]} ({f[3]:g} fps reported)", "url": f[2]} for i, f in enumerate(fast)]}) if fast else "",
])
ix.write_text(h, encoding="utf-8", newline="\n")

# news.html
nw = docs / "news.html"
b = nw.read_text(encoding="utf-8")
posts = re.findall(r'<article class="post" id="([^"]+)">.*?<time>([^<]*)</time>.*?<h2>([^<]+)</h2>(.*?)</article>', b, re.S)
ntitle = "GTA 6 PC news: what every GTA VI PC port shipped | i95"
ndesc = ("Regular reports on the GTA VI (GTA 6) PC ports: fps gains, crash fixes, DLSS and frame generation, "
         "new runtimes, read from every author's commits.")
b = re.sub(r"<title>[^<]*</title>", f"<title>{html.escape(ntitle)}</title>", b, count=1)
b = strip_meta(b, SOCIAL)
b = re.sub(r'<script type="application/ld\+json">.*?</script>\n?', "", b, count=1, flags=re.S) if "<!--seo:start-->" not in b else b
b = head_set(b, [
    f'<meta name="description" content="{html.escape(ndesc)}">',
    '<meta name="theme-color" content="#0b0b10">',
    '<meta property="og:type" content="blog">', '<meta property="og:site_name" content="i95">',
    f'<meta property="og:title" content="{html.escape(ntitle)}">',
    f'<meta property="og:description" content="{html.escape(ndesc)}">',
    f'<meta property="og:url" content="{site}news.html">', f'<meta property="og:image" content="{img}">',
    '<meta name="twitter:card" content="summary_large_image">',
    f'<meta name="twitter:title" content="{html.escape(ntitle)}">',
    f'<meta name="twitter:description" content="{html.escape(ndesc)}">',
    f'<link rel="alternate" type="application/rss+xml" title="i95 News" href="{site}feed.xml">',
    ld({"@context": "https://schema.org", "@type": "Blog", "name": "i95 News", "url": f"{site}news.html",
        "blogPost": [{"@type": "BlogPosting", "headline": text(t), "url": f"{site}news.html#{i}",
                      "author": {"@type": "Organization", "name": "i95"}, "image": img,
                      "description": text(body)[:200]} for i, w, t, body in posts]}),
])
nw.write_text(b, encoding="utf-8", newline="\n")

# feed.xml
items = "".join(
    f"<item><title>{html.escape(text(t))}</title><link>{site}news.html#{i}</link><guid isPermaLink=\"false\">{i}</guid>"
    f"<description>{html.escape(text(body)[:400])}</description></item>" for i, w, t, body in posts)
(docs / "feed.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>i95 News</title>'
    f"<link>{site}news.html</link><description>{html.escape(ndesc)}</description><language>en</language>{items}</channel></rss>\n",
    encoding="utf-8", newline="\n")


# sitemap.xml: lastmod from git (the page's last commit), today for a page changed now.
def lastmod(p):
    out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(p)], cwd=root, capture_output=True, text=True).stdout.strip()
    return out


urls = [(site, docs / "index.html", "daily", "1.0"), (site + "news.html", docs / "news.html", "daily", "0.8")]
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
for u, p, f, pr in urls:
    lm = lastmod(p)
    sm += f"<url><loc>{u}</loc>" + (f"<lastmod>{lm}</lastmod>" if lm else "") + f"<changefreq>{f}</changefreq><priority>{pr}</priority></url>\n"
(docs / "sitemap.xml").write_text(sm + "</urlset>\n", encoding="utf-8", newline="\n")
print(f"seo: {len(fast)} builds at 20+ fps named; {len(faq)} FAQ entries, {len(posts)} posts in the feed")
