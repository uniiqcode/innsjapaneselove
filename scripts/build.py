"""Inns Japanese Love のページを作る（_site/ に書き出す）。

- 場所（エリア）ごとのページ → 宿ごとのページ。外国の人は県ではなく場所で探す（2026-12-16 人の決定）
- 材料は Google マップの日本語のクチコミだけ。楽天の点数・クチコミ・写真・リンクは使わない（affiliate-ops の docs/future/inbound.md）
- status が "ready" の宿だけページにする（Google のクチコミで書いた宿）。"todo" は出さない
- data/site.json の launched が false の間は、すべてのページを noindex にし、サイトマップを出さない
- 予約のリンクは Booking.com を主、Expedia を2つめにする（2026-12-20 人の決定。京都・奈良・遍路も同じ）。
  宿の "links" に {"booking": {"url", "ledger"}, "expedia": {...}} の形で、人が作って affiliate-ops の台帳に
  記録したものだけを入れる（ledger は台帳の行の印）。AI は URL を作らない。リンクがある時だけ表記を出す
"""
import datetime
import glob
import html
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "_site")
e = html.escape
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
# 予約サイトの並び（主 → 2つめ）と、リンクに使ってよいドメイン
PARTNERS = [("booking", "Booking.com", ("booking.com",)), ("expedia", "Expedia", ("expedia.com",))]
DISCLOSURE = ("Some links on this site are affiliate links. If you book through one, we may earn a commission. "
              "We choose inns from Google Maps reviews, not from the booking sites.")
NO_ADS = "This site has no advertising or affiliate links at the moment. If we add booking links, each one will be marked."


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def en_date(s):
    d = datetime.date.fromisoformat(s)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def logo_html(site):
    # ロゴの文字「Inns JP ♥」。ハートは日の丸の赤
    return '<span class="logo"><b>Inns</b> JP <span class="heart">♥</span></span>'


def layout(site, *, title, desc, path, body, crumbs, image=None, affiliate=False):
    url = site["url"] + path
    depth = path.count("/")
    up = "../" * depth
    robots = "" if site["launched"] else '<meta name="robots" content="noindex">\n'
    ld = json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "name": site["name"], "url": site["url"], "inLanguage": "en"},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": site["url"] + p}
            for i, (n, p) in enumerate(crumbs)]},
    ]}, ensure_ascii=False).replace("</", "<\\/")
    nav = " › ".join(
        (f'<a href="{up}{p}">{e(n)}</a>' if i < len(crumbs) - 1 else e(n)) for i, (n, p) in enumerate(crumbs))
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{robots}<link rel="canonical" href="{url}">
<meta name="theme-color" content="#ffffff">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(site["name"])}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{site["url"]}{image or "assets/icon-512.png"}">
<meta name="twitter:card" content="{"summary_large_image" if image else "summary"}">
<link rel="icon" href="{up}assets/icon.svg" type="image/svg+xml">
<link rel="icon" href="{up}assets/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="{up}assets/apple-touch-icon.png">
<link rel="stylesheet" href="{up}assets/style.css">
<script type="application/ld+json">{ld}</script>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="home" href="{up}"><img src="{up}assets/icon.svg" width="40" height="40" alt="">{logo_html(site)}</a>
</div></header>
<main class="wrap">
<nav class="crumbs">{nav}</nav>
{f'<p class="aff-note">Affiliate links on this page. {e(DISCLOSURE)}</p>' if affiliate else ""}
{body}
</main>
<footer class="wrap">
  <p>{e(site["basis"])} We sum up, in our own words, what several guests say; we do not copy or translate individual reviews.</p>
  <p>{e(DISCLOSURE if site.get("_has_links") else NO_ADS)}</p>
  <p><a href="{up}about/">About this site</a></p>
</footer>
</body>
</html>
'''


def rating_line(g):
    note = f"; {e(g['note'])}" if g.get("note") else ""
    return (f'Google Maps rating {e(g["score"])} from {g["count"]:,} reviews '
            f'(as of {en_date(g["checked"])}{note}). We read {e(g["read"])}.')


def inn_links(y):
    """宿の予約リンクを、主 → 2つめの順に返す。台帳の印が無いもの・ドメインが違うものは止める"""
    out = []
    for key, label, hosts in PARTNERS:
        ln = (y.get("links") or {}).get(key)
        if not ln:
            continue
        host = ln["url"].split("/")[2].lower() if ln["url"].startswith("https://") else ""
        if not ln.get("ledger") or not any(host == h or host.endswith("." + h) for h in hosts):
            raise ValueError(f'{y["slug"]}: {key} のリンクは台帳の印と正しいドメインが要る')
        out.append((label, ln["url"]))
    unknown = set(y.get("links") or {}) - {k for k, _, _ in PARTNERS}
    if unknown:
        raise ValueError(f'{y["slug"]}: 知らない予約サイト {sorted(unknown)}')
    return out


def has_links(areas):
    return any(inn_links(y) for a in areas for y in ready(a))


def book_html(y):
    links = inn_links(y)
    if not links:
        return ""
    items = "".join(
        f'<li><a class="book" href="{e(u)}" rel="sponsored nofollow noopener" target="_blank">Check prices on {e(n)}</a> '
        f'<span class="aff">Affiliate link</span></li>' for n, u in links)
    return f'<section class="booking"><h2>Where to book</h2><ul>{items}</ul></section>'


def ready(area):
    return [y for y in area["inns"] if y.get("status") == "ready"]


def thumb_html(area, y, href):
    # 一覧の縮小版。写真がまだ無い宿は何も出さない（場所が空いて見えないように）
    if not y.get("photo"):
        return ""
    ph = area["photos"][y["photo"]]
    return (f'<a class="thumb" href="{href}" tabindex="-1" aria-hidden="true">'
            f'<img src="../{e(thumb_file(ph["file"]))}" width="120" height="90" alt="" loading="lazy"></a>')


def thumb_file(file):
    d, name = os.path.split(file)
    return f"{d}/thumbs/{name}"


def inn_card(area, y, href):
    return f'''<article class="inn">
{thumb_html(area, y, href)}<p class="where">{e(y["where"])}</p>
<h2><a href="{href}">{e(y["name"])}</a> <span lang="ja">{e(y["ja"])}</span></h2>
<p class="lead">{e(y["lead"])}</p>
<p class="src">Google Maps {e(y["google"]["score"])} · {y["google"]["count"]:,} reviews · as of {en_date(y["google"]["checked"])}</p>
<p><a class="more" href="{href}">Read what guests say →</a></p>
</article>'''


def photo_file(area, y):
    return area["photos"][y["photo"]]["file"] if y.get("photo") else None


def photo_html(area, y, up="../../"):
    # 写真は自分で撮ったものだけ（Google・予約サイトの写真は使わない）。y は宿か地域
    if not y.get("photo"):
        return ""
    ph = area["photos"][y["photo"]]
    return (f'<figure class="photo"><img src="{up}{e(ph["file"])}" width="{ph["width"]}" height="{ph["height"]}" '
            f'alt="{e(ph["alt"])}"><figcaption>{e(ph["caption"])}</figcaption></figure>')


def inn_page(site, area, y):
    li = lambda xs: "".join(f"<li>{e(x)}</li>" for x in xs)
    body = f'''<article class="inn one">
<p class="where">{e(y["where"])}</p>
<h1>{e(y["name"])} <span lang="ja">{e(y["ja"])}</span></h1>
{photo_html(area, y)}
<p class="lead">{e(y["lead"])}</p>
<p class="src">{rating_line(y["google"])}</p>
{f'<p class="src">{e(y["other_languages"])}</p>' if y.get("other_languages") else ""}
<h2>What guests keep praising</h2><ul>{li(y["good"])}</ul>
<h2>What might not suit you</h2><ul>{li(y["caveat"])}</ul>
<h2>Travelling alone</h2><p>{e(y["solo"])}</p>
<h2>Getting there</h2><p>{e(y["access"])}</p>
{book_html(y)}
</article>
<section class="note"><h2>Before you book</h2><ul>{li(area["before_you_book"])}</ul></section>
<p><a href="../">← More inns on the {e(area["name"])}</a></p>'''
    return layout(site, title=f'{y["name"]} — {area["name"]} | {site["name"]}',
                  desc=y["lead"], path=f'{area["slug"]}/{y["slug"]}/', body=body, image=photo_file(area, y),
                  affiliate=bool(inn_links(y)),
                  crumbs=[("Home", ""), (area["name"], f'{area["slug"]}/'), (y["name"], f'{area["slug"]}/{y["slug"]}/')])


def area_page(site, area):
    inns = ready(area)
    intro = "".join(f"<p>{e(p)}</p>" for p in area["intro"])
    cards = "\n".join(inn_card(area, y, f'{y["slug"]}/') for y in inns)
    body = f'''<h1>{e(area["title"])}</h1>
{photo_html(area, area, "../")}
<div class="intro">{intro}</div>
<p class="count">{len(inns)} inn{"s" if len(inns) != 1 else ""} so far. We add more as we read their reviews.</p>
{cards}'''
    return layout(site, title=f'{area["title"]} | {site["name"]}', desc=area["intro"][0],
                  path=f'{area["slug"]}/', body=body, image=photo_file(area, area),
                  crumbs=[("Home", ""), (area["name"], f'{area["slug"]}/')])


def home_page(site, areas):
    items = "".join(
        f'<li><a href="{a["slug"]}/">{e(a["name"])}</a> <span class="n">{len(ready(a))} inn{"s" if len(ready(a)) != 1 else ""}</span></li>'
        for a in areas if ready(a))
    body = f'''<h1>{e(site["name"])}</h1>
<p class="catch">{e(site["tagline"])}</p>
<div class="intro"><p>Most reviews of Japan's small inns are written in Japanese. We read the Japanese-language reviews on Google Maps and sum up what guests praise again and again — and what might not suit you.</p>
<p>Pick a place:</p></div>
<ul class="areas">{items}</ul>'''
    return layout(site, title=f'{site["name"]} — {site["tagline"]}', desc=site["tagline"], path="",
                  body=body, crumbs=[("Home", "")])


def about_page(site):
    body = f'''<h1>About this site</h1>
<h2>How we choose inns</h2>
<p>We look for small inns — ryokan, minshuku, pensions and guesthouses — rated 4.0 or higher on Google Maps. A person checks the rating and the date it was checked.</p>
<h2>How we write</h2>
<p>We read the Japanese-language reviews on Google Maps, mostly from overnight guests. We write down only what several guests say, in our own words. We do not copy or translate individual reviews, and we do not use their photos.</p>
<p>"Japanese love" means these inns are praised in Japanese-language reviews. We cannot know the nationality of each reviewer.</p>
<p>We have not stayed at every inn. Ratings and details change; check with the inn before you go.</p>
<h2>Advertising</h2>
<p>{e(DISCLOSURE + " Each affiliate link is marked. Our main booking partner is Booking.com, and Expedia is our second; when an inn is on neither, we still write about it, without a link." if site.get("_has_links") else "This site has no advertising or affiliate links at the moment. If we add booking links later, we may earn a commission when you book through them, and each link will be marked.")}</p>'''
    return layout(site, title=f'About | {site["name"]}', desc=site["tagline"], path="about/",
                  body=body, crumbs=[("Home", ""), ("About", "about/")])


def write(rel, text):
    path = os.path.join(OUT, rel, "index.html") if not rel.endswith(".xml") and not rel.endswith(".txt") else os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def build():
    site = load(os.path.join(ROOT, "data", "site.json"))
    areas = [load(p) for p in sorted(glob.glob(os.path.join(ROOT, "data", "areas", "*.json")))]
    site["_has_links"] = has_links(areas)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, "site"), OUT)
    pages = ["", "about/"]
    write("", home_page(site, areas))
    write("about/", about_page(site))
    for a in areas:
        if not ready(a):
            continue
        write(f'{a["slug"]}/', area_page(site, a))
        pages.append(f'{a["slug"]}/')
        for y in ready(a):
            write(f'{a["slug"]}/{y["slug"]}/', inn_page(site, a, y))
            pages.append(f'{a["slug"]}/{y["slug"]}/')
    if site["launched"]:
        urls = "".join(f"<url><loc>{site['url']}{p}</loc></url>" for p in pages)
        write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n')
        write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {site['url']}sitemap.xml\n")
    else:
        write("robots.txt", "User-agent: *\nAllow: /\n")
    return pages


if __name__ == "__main__":
    print(f"{len(build())} pages")
