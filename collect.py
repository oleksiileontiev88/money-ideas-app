#!/usr/bin/env python3
"""Ежедневный сбор идей заработка в интернете. Только стандартная библиотека, без ключей.

Источники: Hacker News (Algolia), Reddit (top за день), dev.to.
Каждый источник в try/except: не ответил — идём дальше.
Результат — data/ideas.json, его читает страница (index.html).

Оценка — по открытым сигналам (обсуждают ли, названа ли сумма, сколько стоит старт,
нет ли рекламы). Это НЕ проверка, что идея приносит деньги: деньги проверяет владелец
на вкладке «Мои пробы».
"""
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "ideas.json")
UA = "money-ideas-app/1.0 (personal reader)"
ARCHIVE_DAYS = 30
TOP_N = 10
REAL_N = 3

CATS = {
    "ai": ("ИИ-услуги", r"\b(ai|gpt|chatgpt|llm|claude|prompt|automation|automate)\b"),
    "freelance": ("Фриланс и услуги", r"\b(freelanc|client|agency|consult|upwork|fiverr|service|contract)\w*"),
    "content": ("Контент и блог", r"\b(youtube|tiktok|newsletter|blog|podcast|audience|creator|content|affiliate|seo)\w*"),
    "ecom": ("Продажа и перепродажа", r"\b(etsy|ebay|amazon|shopify|dropship|flip|resell|print.on.demand|ecommerce|e-commerce|store)\w*"),
    "digital": ("Цифровые продукты", r"\b(saas|app|template|ebook|course|plugin|extension|notion|digital product|micro-?saas)\w*"),
    "local": ("Офлайн и местные услуги", r"\b(lawn|clean|pressure wash|window|local|detailing|car wash|vending|laundry|airbnb|rental)\w*"),
}
OTHER = ("Другое", "")

# Слова, по которым узнаём, что это продажа «секрета» или реклама, а не опыт
AD = re.compile(
    r"\b(get rich|guru|dm me|link in bio|join my|my course|masterclass|webinar|"
    r"limited spots|secret method|guaranteed|100% passive|financial freedom in|"
    r"free ebook|coupon|promo code|giveaway|affiliate link|sign up now)\b", re.I)
IDEA = re.compile(
    r"(side ?hustle|passive income|made \$|\$\s?\d[\d,\.]*\s?k?\s?(/|per|a)\s?(mo|month|year|yr|week)|"
    r"revenue|mrr|profit|bootstrapp|per month|a month|monthly income|earn(ed|ing|s)\b|"
    r"business idea|first (client|customer|sale)|quit my job)", re.I)
# Запуски продуктов и вопросы — не опыт заработка
NOISE = re.compile(r"^(ask|show|launch|tell) hn|\bfree\b.*\b(calculator|tool|generator)\b|\(20[01]\d\)", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,\.]*)\s?(k|K|m|M)?")
PROOF = re.compile(r"\b(revenue|mrr|profit|earned|made|income|paid|sales|clients?)\b", re.I)
CHEAP = re.compile(r"\b(\$0|free|no money|no budget|zero cost|no investment|from scratch|laptop|phone|no experience)\b", re.I)
BAIT = re.compile(r"(could|can|will|might) make you|\b\d+ (passive income |side hustle |business )?ideas\b|a day\b|per day\b|overnight|ignore", re.I)
COSTLY = re.compile(r"\b(inventory|franchise|loan|rent a|buy a|invested \$\d{4,}|warehouse|equipment|truck)\b", re.I)


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def src_hn(now):
    out = []
    since = int(now) - 14 * 86400
    for q in ("side hustle", "passive income", "bootstrapped", "indie hacker", "per month revenue", "freelance", "my business", "solo founder", "make money online", "profitable"):
        url = ("https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=30"
               "&numericFilters=created_at_i>%d&query=%s" % (since, urllib.parse.quote(q)))
        time.sleep(0.5)
        for h in get_json(url).get("hits", []):
            if not h.get("title"):
                continue
            out.append({
                "title": h["title"],
                "url": h.get("url") or "https://news.ycombinator.com/item?id=" + str(h.get("objectID")),
                "discuss": "https://news.ycombinator.com/item?id=" + str(h.get("objectID")),
                "source": "Hacker News",
                "points": h.get("points") or 0,
                "comments": h.get("num_comments") or 0,
                "ts": h.get("created_at_i") or int(now),
            })
    return out


def src_reddit(now):
    out = []
    for sub in ("sidehustle", "Entrepreneur", "passive_income", "SideProject", "juststart", "EntrepreneurRideAlong"):
        url = "https://www.reddit.com/r/%s/top.json?t=day&limit=25" % sub
        try:
            children = get_json(url).get("data", {}).get("children", [])
        except Exception:
            if not out and sub != "sidehustle":
                raise  # Reddit закрыт целиком — не мучаем остальные
            raise
        for c in children:
            d = c.get("data", {})
            if d.get("over_18") or not d.get("title"):
                continue
            out.append({
                "title": d["title"],
                "url": "https://www.reddit.com" + d.get("permalink", ""),
                "discuss": "https://www.reddit.com" + d.get("permalink", ""),
                "source": "Reddit r/" + sub,
                "points": d.get("score") or 0,
                "comments": d.get("num_comments") or 0,
                "ts": int(d.get("created_utc") or now),
            })
        time.sleep(1)
    return out


def src_devto(now):
    out = []
    for tag in ("sidehustle", "freelance", "indiehackers"):
        url = "https://dev.to/api/articles?tag=%s&top=7&per_page=25" % tag
        time.sleep(3)
        for a in get_json(url):
            out.append({
                "title": a.get("title", ""),
                "url": a.get("url", ""),
                "discuss": a.get("url", ""),
                "source": "dev.to",
                "points": a.get("public_reactions_count") or 0,
                "comments": a.get("comments_count") or 0,
                "ts": int(now),
            })
    return out



FEEDS = (
    ("Medium", "https://medium.com/feed/tag/side-hustle"),
    ("Medium", "https://medium.com/feed/tag/passive-income"),
    ("Medium", "https://medium.com/feed/tag/freelancing"),
    ("Medium", "https://medium.com/feed/tag/make-money-online"),
    ("Medium", "https://medium.com/feed/tag/solopreneur"),
    ("Product Hunt", "https://www.producthunt.com/feed"),
    ("Lobsters", "https://lobste.rs/t/practices.rss"),
)


def parse_feed(xml, source, now):
    """RSS 2.0 и Atom. Голосов и комментариев в ленте нет — ставим 0."""
    out = []
    root = ET.fromstring(xml)
    for it in list(root.iter("item")) + list(root.iter("{http://www.w3.org/2005/Atom}entry")):
        title = (it.findtext("title") or it.findtext("{http://www.w3.org/2005/Atom}title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not link:
            le = it.find("{http://www.w3.org/2005/Atom}link")
            link = le.get("href") if le is not None else ""
        if title and link:
            out.append({"title": title, "url": link, "discuss": link, "source": source,
                        "points": 0, "comments": 0, "ts": int(now)})
    return out


def src_rss(now):
    out, errors = [], 0
    for name, url in FEEDS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                got = parse_feed(r.read(), name, now)
            print("  %s %s: %d" % (name, url.rsplit("/", 1)[-1], len(got)))
            out += got
        except Exception as e:
            errors += 1
            print("  %s: не ответил (%s)" % (url, e), file=sys.stderr)
        time.sleep(1)
    if not out:
        raise RuntimeError("ни одна лента не ответила")
    return out

SOURCES = (("Hacker News", src_hn), ("Reddit", src_reddit), ("dev.to", src_devto), ("Ленты", src_rss))


def norm(title):
    return re.sub(r"[^a-z0-9а-я]+", " ", title.lower()).strip()


def category(title):
    for key, (name, rx) in CATS.items():
        if re.search(rx, title, re.I):
            return key, name
    return "other", OTHER[0]


def money_amount(title):
    best = 0.0
    for num, suf in MONEY.findall(title):
        try:
            v = float(num.replace(",", ""))
        except ValueError:
            continue
        v *= {"k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6}.get(suf, 1)
        best = max(best, v)
    return best


def score(item):
    """Возвращает (балл 0..100, причины, флаги). Всё по открытым сигналам."""
    t = item["title"]
    if AD.search(t) or NOISE.search(t) or not IDEA.search(t) or len(t) < 15:
        return None
    pts, why = 0.0, []
    demand = math.log10(1 + item["points"] + 2 * item["comments"])  # 0..~4
    if item["points"] == 0 and item["comments"] == 0:
        demand = 1.2  # у лент нет голосов — средний интерес
    pts += min(demand, 3.5) / 3.5 * 40
    if item["comments"] >= 20:
        why.append("активно обсуждают (%d комментариев)" % item["comments"])
    elif item["points"] >= 100:
        why.append("много голосов (%d)" % item["points"])
    amount = money_amount(t)
    bait = bool(BAIT.search(t))
    proof = bool(PROOF.search(t)) and amount > 0 and not bait
    if bait:
        pts -= 15
        why.append("похоже на кликбейт")
    if proof:
        pts += 25
        why.append("названа сумма ($%s)" % ("{:,.0f}".format(amount)))
    elif amount > 0:
        pts += 8
    cheap = bool(CHEAP.search(t))
    costly = bool(COSTLY.search(t))
    if cheap:
        pts += 20
        why.append("можно начать почти без денег")
    if costly:
        pts -= 15
        why.append("нужны вложения")
    if amount >= 1_000_000:  # «заработал миллион» — почти всегда не про вас
        pts -= 15
    pts += 10 if item["source"] != "dev.to" else 4
    return max(0, min(100, round(pts))), why, {"proof": proof, "cheap": cheap, "costly": costly}


def build(items, now):
    seen, scored = set(), []
    for it in items:
        k = norm(it["title"])
        if not k or k in seen:
            continue
        seen.add(k)
        res = score(it)
        if not res:
            continue
        s, why, flags = res
        ck, cn = category(it["title"])
        scored.append({
            "id": k.replace(" ", "-")[:60],
            "title": it["title"], "url": it["url"], "discuss": it["discuss"],
            "source": it["source"], "points": it["points"], "comments": it["comments"],
            "score": s, "why": why, "proof": flags["proof"], "cheap": flags["cheap"],
            "cat": ck, "cat_name": cn, "date": time.strftime("%Y-%m-%d", time.gmtime(now)),
        })
    scored.sort(key=lambda x: -x["score"])
    return scored


def pick_real(top):
    """Самые реальные: с названной суммой и без больших вложений."""
    real = [x for x in top if x["proof"] and x["score"] >= 40]
    real.sort(key=lambda x: (not x["cheap"], -x["score"]))
    return [x["id"] for x in real[:REAL_N]]


def merge(old, today, now, missing):
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    top = today[:TOP_N]
    cutoff = time.strftime("%Y-%m-%d", time.gmtime(now - ARCHIVE_DAYS * 86400))
    ids = {x["id"] for x in top}
    archive = [x for x in old.get("archive", []) if x["id"] not in ids and x["date"] >= cutoff]
    archive = (top + archive)[:300]
    return {
        "updated": day, "ts": int(now), "missing": missing,
        "today": top, "real": pick_real(top), "archive": archive,
    }


def main():
    now = time.time()
    items, missing = [], []
    for name, fn in SOURCES:
        try:
            got = fn(now)
            print("%s: %d" % (name, len(got)))
            items += got
        except Exception as e:  # источник не ответил — не страшно
            print("%s: не ответил (%s)" % (name, e), file=sys.stderr)
            missing.append(name)
    if not items:
        print("Ни один источник не ответил, файл не меняю", file=sys.stderr)
        return 1
    try:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = {}
    data = merge(old, build(items, now), now, missing)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("Готово: %d идей сегодня, %d «реальных»" % (len(data["today"]), len(data["real"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
