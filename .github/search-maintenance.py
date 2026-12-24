"""Find changed published HTML and submit it to the Yandex Webmaster queue."""
import concurrent.futures
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

HOST = "prostostone.github.io"
BASE = "https://" + HOST
API = "https://api.webmaster.yandex.net/v4"
MAIN = [BASE + path for path in ("/", "/Monophenomenalism/index.html", "/yavlenie/", "/second-reading/", "/Justresearch/", "/map/")]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect())


def read(url, data=None, token=None):
    headers = {"User-Agent": "ProstoStone indexing maintenance"}
    if token:
        headers.update(Authorization="OAuth " + token, Accept="application/json")
    if data is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    with OPENER.open(urllib.request.Request(url, data=data, headers=headers), timeout=12) as res:
        data = res.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError("Response too large")
        return data, res.headers


def on_site(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and p.netloc == HOST and not p.fragment


def sitemap():
    pending, visited, pages = [BASE + "/sitemap.xml"], set(), set()
    while pending:
        url = pending.pop()
        if url in visited:
            continue
        if not on_site(url) or len(visited) >= 20:
            raise ValueError("Unexpected sitemap scope")
        visited.add(url)
        root = ET.fromstring(read(url)[0])
        kind = root.tag.rsplit("}", 1)[-1]
        if kind not in {"urlset", "sitemapindex"}:
            raise ValueError("Not a sitemap")
        locs = [x.text.strip() for x in root.findall("./*/{*}loc") if x.text]
        if not all(on_site(x) for x in locs):
            raise ValueError("Sitemap links outside approved host")
        if kind == "sitemapindex":
            pending.extend(locs)
        else:
            pages.update(x for x in locs if not re.search(r"\.(?:pdf|txt|xml|json|rss|png|jpe?g|gif|webp|svg|mp3|wav|ogg|mp4)(?:\?|$)", x, re.I))
    if not pages or len(pages) > 1000:
        raise ValueError("Unexpected sitemap size")
    return pages


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip, self.tokens, self.canonicals, self.robots = None, [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in {"script", "style", "template"} and not self.skip:
            self.skip = tag
        if self.skip:
            return
        if tag == "link" and "canonical" in (a.get("rel") or "").lower().split():
            self.canonicals.append(a.get("href") or "")
        if tag == "meta":
            name, val = (a.get("name") or "").lower(), a.get("content") or ""
            if name in {"robots", "googlebot", "yandex"}:
                self.robots.append(val)
            if name == "description":
                self.tokens.append(val)
        if tag in {"a", "img"}:
            val = a.get("href" if tag == "a" else "src") or ""
            self.tokens.extend([val if tag == "a" else val.split("?", 1)[0], a.get("alt") or ""])

    def handle_endtag(self, tag):
        if tag == self.skip:
            self.skip = None

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.tokens.append(" ".join(data.split()))


def probe(url):
    try:
        data, headers = read(url)
        if headers.get_content_type() != "text/html":
            return "skip", "not HTML"
        page = Page()
        page.feed(data.decode(headers.get_content_charset() or "utf-8", errors="replace"))
        if re.search(r"\b(?:noindex|none)\b", " ".join(page.robots + headers.get_all("X-Robots-Tag", [])), re.I):
            return "skip", "noindex"
        if len(page.canonicals) != 1 or urllib.parse.urljoin(url, page.canonicals[0]) != url:
            return "skip", "canonical does not match sitemap URL"
        return "ok", hashlib.sha256("\n".join(filter(None, page.tokens)).encode()).hexdigest()
    except urllib.error.HTTPError as ex:
        return ("skip" if 300 <= ex.code <= 399 or ex.code in (404, 410) else "retry", f"HTTP {ex.code}")
    except (OSError, ValueError):
        return "retry", "request failed"


def api(path, token, body=None):
    return json.loads(read(API + path, body, token)[0])


def yandex(pending, token):
    if not token:
        return set(), "ожидает подключения OAuth", False
    if not pending:
        return set(), "нет новых адресов", False
    done = set()
    try:
        uid = int(api("/user", token)["user_id"])
        sites = api(f"/user/{uid}/hosts", token)["hosts"]
        matching = [x for x in sites if x.get("verified") and x.get("ascii_host_url", "").rstrip("/") == BASE]
        if len(matching) != 1:
            return done, "подтверждённый HTTPS-сайт не найден в аккаунте", True
        path = f"/user/{uid}/hosts/{urllib.parse.quote(matching[0]['host_id'], safe='')}/recrawl"
        quota = min(30, int(api(path + "/quota", token)["quota_remainder"]))
        duplicates = 0
        for url in pending[:quota]:
            try:
                result = api(path + "/queue", token, {"url": url})
            except urllib.error.HTTPError as e:
                if e.code == 409:
                    duplicates += 1
                    continue
                if e.code == 429:
                    break
                return done, f"API вернул HTTP {e.code}; остаток очереди сохранён", True
            if not result.get("task_id"):
                return done, "ответ без идентификатора заявки", True
            done.add(url)
        return done, f"принято: {len(done)}; уже в очереди Вебмастера: {duplicates}", False
    except urllib.error.HTTPError as e:
        return done, f"API вернул HTTP {e.code}; проверьте OAuth и права сайта", True
    except (OSError, ValueError, KeyError, TypeError):
        return done, "сбой API; очередь сохранена", True


def scan(state, results, bootstrap=False):
    first = state is None
    state = state or {"pages": {}, "pending": []}
    old = state["pages"]
    ready = {u for u, (kind, _) in results.items() if kind == "ok"}
    retry = {u for u, (kind, _) in results.items() if kind == "retry"}
    changes = {u for u in ready if old.get(u) != results[u][1]}
    current = {u: d for u, d in old.items() if u in retry}
    current.update({u: results[u][1] for u in ready})
    queued = set(state["pending"]) | (set(MAIN) & ready if first else changes)
    if bootstrap:
        queued |= set(MAIN) & ready
    queued &= ready | retry
    sort_key = lambda u: (MAIN.index(u) if u in MAIN else len(MAIN), u)
    return current, queued, sorted(queued & ready, key=sort_key), changes


def main():
    infile, outfile = map(Path, sys.argv[1:3])
    prior = json.loads(infile.read_text()) if infile.exists() else None
    urls = sorted(sitemap())
    try:
        robots = read(BASE + '/robots.txt')[0].decode('utf-8-sig')
        google = 'sitemap указан в robots.txt' if re.search(r'^\s*Sitemap:\s*' + re.escape(BASE + '/sitemap.xml') + r'\s*
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = dict(zip(urls, pool.map(probe, urls)))
    skipped = {u: value for u, (kind, value) in results.items() if kind != "ok"}
    if len(skipped) > len(urls) // 2:
        raise RuntimeError("Too many unavailable or noncanonical pages; state was not replaced")
    seen, queued, eligible, changes = scan(prior, results, os.getenv("INDEX_BOOTSTRAP") == "true")
    done, report, failed = yandex(eligible, os.getenv("YANDEX_WEBMASTER_TOKEN"))
    leftover = sorted(queued - done)
    outfile.write_text(json.dumps({"pages": seen, "pending": leftover}, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    lines = [
        "### Публикации и переобход", "",
        f"- Sitemap: {len(urls)} HTML-адресов, проверено без замечаний: {len(urls) - len(skipped)}.",
        f"- Изменений: {len(changes) if prior else 0}{'' if prior else ' (первый срез; в очереди только основные страницы)'}.",
        f"- Яндекс: {report}. Ждут отправки: {len(leftover)}.",
        f"- Google: {google}. Индексация этим запуском не запрашивается; требуется отдельный доступ к Search Console для статуса.",
    ]
    if skipped:
        lines += ["", "Проверить URL (первые 20):", ""] + [f"- {u}: {status}" for u, status in list(sorted(skipped.items()))[:20]]
    if changes and prior:
        lines += ["", "Новые или изменённые URL (первые 30):", ""] + ["- " + u for u in sorted(changes)[:30]]
    summary = "\n".join(lines) + "\n"
    print(summary)
    if target := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(target, "a") as out:
            out.write(summary)
    if failed:
        sys.exit(2)


if __name__ == "__main__":
    main()
, robots, re.I | re.M) else 'в robots.txt нет ссылки на общий sitemap'
    except (OSError, ValueError):
        google = 'не удалось прочитать robots.txt'
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results = dict(zip(urls, pool.map(probe, urls)))
    skipped = {u: value for u, (kind, value) in results.items() if kind != "ok"}
    if len(skipped) > len(urls) // 2:
        raise RuntimeError("Too many unavailable or noncanonical pages; state was not replaced")
    seen, queued, eligible, changes = scan(prior, results, os.getenv("INDEX_BOOTSTRAP") == "true")
    done, report, failed = yandex(eligible, os.getenv("YANDEX_WEBMASTER_TOKEN"))
    leftover = sorted(queued - done)
    outfile.write_text(json.dumps({"pages": seen, "pending": leftover}, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    lines = [
        "### Публикации и переобход", "",
        f"- Sitemap: {len(urls)} HTML-адресов, проверено без замечаний: {len(urls) - len(skipped)}.",
        f"- Изменений: {len(changes) if prior else 0}{'' if prior else ' (первый срез; в очереди только основные страницы)'}.",
        f"- Яндекс: {report}. Ждут отправки: {len(leftover)}.",
        "- Google: используется публичный sitemap; этот запуск не запрашивает индексацию и не читает закрытый отчёт Search Console.",
    ]
    if skipped:
        lines += ["", "Проверить URL (первые 20):", ""] + [f"- {u}: {status}" for u, status in list(sorted(skipped.items()))[:20]]
    if changes and prior:
        lines += ["", "Новые или изменённые URL (первые 30):", ""] + ["- " + u for u in sorted(changes)[:30]]
    summary = "\n".join(lines) + "\n"
    print(summary)
    if target := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(target, "a") as out:
            out.write(summary)
    if failed:
        sys.exit(2)


if __name__ == "__main__":
    main()
