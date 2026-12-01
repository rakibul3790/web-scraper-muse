"""
Web Scraper Muse - core scraper (no API key needed)
- YouTube word mentioned -> only YouTube results
- No YouTube mention -> video pages from the whole web
- A URL given -> scrape that page: title, description, all links
Uses only public pages + DuckDuckGo HTML search. No login, no paid API.
Login / captcha / paywalled pages are reported as blocked, not faked.
"""
import re, html
from urllib.parse import urljoin, urlparse, quote_plus
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
VIDEO_DOMAINS = ("youtube.com", "youtu.be", "vimeo.com", "dailymotion.com", "tiktok.com")
YOUTUBE_WORDS = ("youtube", "ইউটিউব", "yt")

def detect_mode(text: str) -> str:
    t = (text or "").lower()
    if any(w in t for w in YOUTUBE_WORDS):
        return "youtube"
    if re.search(r"https?://\S+", text or ""):
        return "url"
    return "web"

def clean_topic(text: str) -> str:
    t = re.sub(r"https?://\S+", "", text or "")
    for w in ("youtube", "ইউটিউব", "ভিডিও", "video", "খুঁজে দাও", "খুজে দাও", "দেখাও"):
        t = t.replace(w, " ")
    return re.sub(r"\s+", " ", t).strip() or text

def _ddg_search(query: str, limit: int = 10):
    """DuckDuckGo HTML search - returns [{title, url, snippet}]"""
    r = requests.get("https://html.duckduckgo.com/html/",
                     params={"q": query}, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    out, seen = [], set()
    for a in soup.select("a.result__a"):
        url = a.get("href", "")
        title = a.get_text(" ", strip=True)
        if not url or url in seen or not title:
            continue
        seen.add(url)
        snippet = ""
        parent = a.find_parent("div", class_="result")
        if parent:
            s = parent.select_one(".result__snippet")
            snippet = s.get_text(" ", strip=True) if s else ""
        out.append({"title": html.unescape(title), "url": url,
                    "snippet": snippet, "source": urlparse(url).netloc})
        if len(out) >= limit:
            break
    return out

def search_youtube(topic: str, limit: int = 10):
    """YouTube-only: DDG restricted to youtube.com, then keep video/watch links."""
    results = _ddg_search(f"site:youtube.com {topic}", limit=limit * 2)
    videos, seen = [], set()
    for r in results:
        if "youtube.com/watch" not in r["url"] and "youtu.be/" not in r["url"]:
            continue
        if r["url"] in seen:
            continue
        seen.add(r["url"])
        videos.append({**r, "type": "video", "platform": "YouTube"})
        if len(videos) >= limit:
            break
    return videos

def search_web_videos(topic: str, limit: int = 10):
    """Whole-web video search: keep only pages on known video platforms / with /watch, /video/."""
    results = _ddg_search(f"{topic} video", limit=limit * 3)
    videos, seen = [], set()
    for r in results:
        host = urlparse(r["url"]).netloc.lower()
        is_video = any(d in host for d in VIDEO_DOMAINS) or "/watch" in r["url"] or "/video/" in r["url"]
        if not is_video or r["url"] in seen:
            continue
        seen.add(r["url"])
        platform = "YouTube" if "youtube" in host or "youtu.be" in host else host.replace("www.", "")
        videos.append({**r, "type": "video", "platform": platform})
        if len(videos) >= limit:
            break
    return videos

def scrape_url(url: str, limit: int = 50):
    """Scrape one public page: title, description, all content links (deduped)."""
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else url
    desc = ""
    m = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    if m:
        desc = m.get("content", "")
    links, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(url, a["href"]).split("#")[0]
        text = a.get_text(" ", strip=True)
        if not href.startswith("http") or href in seen or href.rstrip("/") == url.rstrip("/"):
            continue
        seen.add(href)
        links.append({"title": text or href, "url": href,
                      "source": urlparse(href).netloc,
                      "is_video": any(d in urlparse(href).netloc for d in VIDEO_DOMAINS)})
        if len(links) >= limit:
            break
    return {"title": title, "description": desc, "url": url, "links": links}

def search(text: str, limit: int = 10):
    mode = detect_mode(text)
    if mode == "url":
        url = re.search(r"https?://\S+", text).group(0)
        page = scrape_url(url)
        return {"mode": "url", "query": text, "page": page, "results": page["links"]}
    topic = clean_topic(text)
    if mode == "youtube":
        return {"mode": "youtube", "query": topic, "results": search_youtube(topic, limit)}
    return {"mode": "web", "query": topic, "results": search_web_videos(topic, limit)}
