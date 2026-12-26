#!/usr/bin/env python3
"""Zero-dependency compliant web crawler & RAG Markdown draft template.

Educational & personal knowledge-base ingestion template built solely with the
Python 3 standard library. Enforces strict compliance boundaries:
  1. Transparent User-Agent identification.
  2. Strict RFC 9309 robots.txt & Crawl-Delay compliance (fail-closed on 5xx/429).
  3. Per-domain rate limiting and polite Retry-After backoff on 429/503.
  4. HTTP conditional caching (ETag / Last-Modified -> 304 Not Modified).
  5. Immediate abort on 401/403 or CAPTCHA / anti-bot challenge pages (never bypasses).
  6. Boilerplate stripping + HTML-to-Markdown conversion with draft RAG Frontmatter
     (`index: false` by default for manual quality & license review).
"""

from __future__ import annotations

import argparse
import dataclasses
import email.utils
import hashlib
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import time
from typing import Callable, Dict, Iterable, List, Optional, Tuple
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request
from urllib import robotparser


DEFAULT_USER_AGENT = "PersonalRAGPoliteCrawler/1.0 (+local-personal-knowledge-base; respects-robots-txt)"

_TRACKING_PARAMS = frozenset(
    {
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "ref",
        "spm",
        "utm_campaign",
        "utm_content",
        "utm_id",
        "utm_medium",
        "utm_source",
        "utm_term",
    }
)

_CHALLENGE_MARKERS = (
    "verify you are human",
    "cf-turnstile",
    "challenges.cloudflare.com",
    "g-recaptcha",
    "h-captcha",
    "captcha-delivery",
    "please complete the security check",
    "bot verification required",
)


def normalize_url(raw_url: str) -> str:
    """Canonicalize URLs to prevent spider traps and duplicate fetches."""
    parsed = urllib_parse.urlsplit(raw_url.strip())
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme (only http/https allowed): {raw_url}")
    if not parsed.hostname:
        raise ValueError(f"Missing hostname in URL: {raw_url}")

    host = parsed.hostname.lower()
    port = parsed.port
    if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        port = None
    netloc = f"{host}:{port}" if port is not None else host

    path = re.sub(r"/{2,}", "/", parsed.path or "/")
    query_pairs = urllib_parse.parse_qsl(parsed.query, keep_blank_values=False)
    filtered_pairs = sorted(
        (k, v)
        for k, v in query_pairs
        if k.lower() not in _TRACKING_PARAMS and not k.lower().startswith("utm_")
    )
    query = urllib_parse.urlencode(filtered_pairs, doseq=True)
    return urllib_parse.urlunsplit((scheme, netloc, path, query, ""))


def origin_of(url: str) -> str:
    parsed = urllib_parse.urlsplit(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def detect_access_or_challenge(status_code: int, headers: Dict[str, str], body: str) -> Optional[str]:
    """Return a non-empty reason if the response indicates access control or a bot/CAPTCHA challenge."""
    if status_code in (401, 403, 407):
        return f"HTTP {status_code} access control / authorization boundary"

    lower_headers = {k.lower(): v.lower() for k, v in headers.items()}
    if "challenge" in lower_headers.get("cf-mitigated", ""):
        return "Edge challenge header detected (cf-mitigated)"
    if "privatetoken" in lower_headers.get("www-authenticate", ""):
        return "Privacy Pass / challenge authentication required"

    sample = body[:12000].lower()
    for marker in _CHALLENGE_MARKERS:
        if marker in sample:
            return f"Interactive/anti-bot challenge marker detected ({marker})"
    return None


def parse_retry_after(value: Optional[str], now: Optional[float] = None) -> Optional[float]:
    """Parse HTTP Retry-After header (delta-seconds or HTTP-date)."""
    if not value:
        return None
    stripped = value.strip()
    if stripped.isdigit():
        return float(int(stripped))
    try:
        dt = email.utils.parsedate_to_datetime(stripped)
        if dt is not None:
            current = time.time() if now is None else now
            return max(0.0, dt.timestamp() - current)
    except (TypeError, ValueError):
        return None
    return None


class _BoilerplateStrippingMarkdownParser(HTMLParser):
    """Minimal zero-dependency HTML-to-Markdown converter that drops page boilerplate."""

    _SKIP_TAGS = frozenset({"script", "style", "noscript", "nav", "footer", "aside", "form", "svg", "iframe"})
    _HEADING_LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str = ""
        self._in_title = False
        self._skip_depth = 0
        self._in_pre = False
        self._in_code = False
        self._current_block: List[str] = []
        self._blocks: List[str] = []
        self._prefix_stack: List[str] = []

    def _flush_block(self) -> None:
        raw = "".join(self._current_block)
        self._current_block.clear()
        if not raw:
            return
        if self._in_pre:
            cleaned = raw.strip("\n")
            if cleaned:
                self._blocks.append(f"```\n{cleaned}\n```")
            return
        normalized = re.sub(r"[ \t\r\n]+", " ", raw).strip()
        if normalized:
            prefix = "".join(self._prefix_stack)
            self._blocks.append(f"{prefix}{normalized}")

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        low = tag.lower()
        if low == "title":
            self._in_title = True
            return
        if low in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        if low in self._HEADING_LEVELS:
            self._flush_block()
            self._prefix_stack.append("#" * self._HEADING_LEVELS[low] + " ")
        elif low == "p":
            self._flush_block()
        elif low == "li":
            self._flush_block()
            self._prefix_stack.append("- ")
        elif low == "blockquote":
            self._flush_block()
            self._prefix_stack.append("> ")
        elif low == "pre":
            self._flush_block()
            self._in_pre = True
        elif low == "code" and not self._in_pre:
            self._in_code = True
            self._current_block.append("`")
        elif low == "br" and not self._in_pre:
            self._current_block.append(" ")

    def handle_endtag(self, tag: str) -> None:
        low = tag.lower()
        if low == "title":
            self._in_title = False
            return
        if low in self._SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if low in self._HEADING_LEVELS:
            self._flush_block()
            if self._prefix_stack:
                self._prefix_stack.pop()
        elif low == "p":
            self._flush_block()
        elif low == "li":
            self._flush_block()
            if self._prefix_stack:
                self._prefix_stack.pop()
        elif low == "blockquote":
            self._flush_block()
            if self._prefix_stack:
                self._prefix_stack.pop()
        elif low == "pre":
            self._flush_block()
            self._in_pre = False
        elif low == "code" and not self._in_pre and self._in_code:
            self._current_block.append("`")
            self._in_code = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
            return
        if self._skip_depth > 0:
            return
        self._current_block.append(data)

    def finalize(self) -> Tuple[str, str]:
        self._flush_block()
        clean_title = re.sub(r"\s+", " ", html.unescape(self.title)).strip()
        return clean_title, "\n\n".join(self._blocks).strip()


def html_to_rag_markdown(html_text: str) -> Tuple[str, str]:
    """Extract main content when present and convert HTML to clean RAG-friendly Markdown."""
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html_text, flags=re.IGNORECASE | re.DOTALL)
    extracted_title = re.sub(r"\s+", " ", html.unescape(title_match.group(1))).strip() if title_match else ""

    target_html = html_text
    for container in ("main", "article"):
        match = re.search(
            rf"<{container}\b[^>]*>(.*?)</{container}>",
            html_text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match and len(match.group(1).strip()) >= 80:
            target_html = match.group(1)
            break

    parser = _BoilerplateStrippingMarkdownParser()
    parser.feed(target_html)
    parser.close()
    parsed_title, markdown_body = parser.finalize()
    return (extracted_title or parsed_title or "Untitled Captured Document"), markdown_body


@dataclasses.dataclass
class CrawlRecord:
    url: str
    status: str
    http_status: Optional[int] = None
    reason: str = ""
    output_path: Optional[str] = None
    etag: Optional[str] = None
    content_sha256: Optional[str] = None


class ConditionalCache:
    """Persist ETag / Last-Modified metadata per canonical URL for HTTP 304 sync."""

    def __init__(self, path: Optional[Path]) -> None:
        self.path = path
        self._entries: Dict[str, Dict[str, str]] = {}
        if path and path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._entries = loaded
            except (OSError, json.JSONDecodeError):
                self._entries = {}

    def get(self, url: str) -> Dict[str, str]:
        return dict(self._entries.get(url, {}))

    def set(self, url: str, entry: Dict[str, str]) -> None:
        self._entries[url] = entry
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._entries, ensure_ascii=False, indent=2), encoding="utf-8")


class RobotsPolicyCache:
    """RFC 9309 robots.txt policy cache that fails closed on 5xx / 429 / network errors."""

    def __init__(
        self,
        user_agent: str,
        timeout_sec: float = 10.0,
        urlopen_fn: Callable[..., object] = urllib_request.urlopen,
    ) -> None:
        self.user_agent = user_agent
        self.timeout_sec = timeout_sec
        self._urlopen = urlopen_fn
        self._cache: Dict[str, Tuple[bool, Optional[robotparser.RobotFileParser], Optional[float]]] = {}

    def _load(self, origin: str) -> Tuple[bool, Optional[robotparser.RobotFileParser], Optional[float]]:
        if origin in self._cache:
            return self._cache[origin]

        robots_url = f"{origin}/robots.txt"
        req = urllib_request.Request(robots_url, headers={"User-Agent": self.user_agent})
        rp = robotparser.RobotFileParser()
        rp.set_url(robots_url)
        try:
            with self._urlopen(req, timeout=self.timeout_sec) as resp:
                raw = resp.read(512 * 1024).decode("utf-8", errors="replace")
            rp.parse(raw.splitlines())
            delay = rp.crawl_delay(self.user_agent)
            crawl_delay = float(delay) if delay is not None else None
            result = (True, rp, crawl_delay)
        except urllib_error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429:
                # RFC 9309: 4xx (except 429) -> no robots.txt restrictions declared.
                result = (True, None, None)
            else:
                # RFC 9309: 5xx or 429 -> temporary full disallow (fail closed).
                result = (False, None, None)
        except (urllib_error.URLError, TimeoutError, OSError):
            result = (False, None, None)

        self._cache[origin] = result
        return result

    def check(self, url: str) -> Tuple[bool, Optional[float], str]:
        origin = origin_of(url)
        ok, rp, crawl_delay = self._load(origin)
        if not ok:
            return False, None, "robots.txt unavailable (5xx/429/network error); failing closed per RFC 9309"
        if rp is None:
            return True, crawl_delay, ""
        if not rp.can_fetch(self.user_agent, url):
            return False, crawl_delay, "Disallowed by target site robots.txt"
        return True, crawl_delay, ""


class PoliteCrawler:
    """Strictly compliant single-process crawler template for personal RAG ingestion."""

    def __init__(
        self,
        out_dir: Path,
        cache_path: Optional[Path] = None,
        user_agent: str = DEFAULT_USER_AGENT,
        min_delay_sec: float = 1.0,
        timeout_sec: float = 15.0,
        max_retries: int = 2,
        max_retry_after_sec: float = 30.0,
        stage: int = 6,
        domain: str = "web-captured",
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
        urlopen_fn: Callable[..., object] = urllib_request.urlopen,
    ) -> None:
        self.out_dir = out_dir
        self.user_agent = user_agent
        self.min_delay_sec = max(0.0, min_delay_sec)
        self.timeout_sec = timeout_sec
        self.max_retries = max(0, max_retries)
        self.max_retry_after_sec = max(1.0, max_retry_after_sec)
        self.stage = stage
        self.domain = domain
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._urlopen = urlopen_fn
        self._last_request_by_host: Dict[str, float] = {}
        self.robots = RobotsPolicyCache(
            user_agent=user_agent,
            timeout_sec=timeout_sec,
            urlopen_fn=urlopen_fn,
        )
        self.cache = ConditionalCache(cache_path)

    def _wait_politely(self, host: str, required_delay: float) -> None:
        last = self._last_request_by_host.get(host)
        if last is not None and required_delay > 0:
            elapsed = self._clock() - last
            remaining = required_delay - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_request_by_host[host] = self._clock()

    def _build_draft_markdown(
        self,
        canonical_url: str,
        title: str,
        body_markdown: str,
        etag: Optional[str],
        content_sha256: str,
    ) -> Tuple[str, str]:
        slug_hash = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:10]
        doc_id = f"captured-{slug_hash}"
        fetched_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        safe_title = title.replace('"', "'")
        summary_line = re.sub(r"\s+", " ", body_markdown[:140]).strip().replace('"', "'")
        frontmatter = [
            "---",
            f"id: {doc_id}",
            f'title: "{safe_title}"',
            f"stage: {self.stage}",
            f"domain: {self.domain}",
            "status: draft",
            "difficulty: intermediate",
            "index: false",
            "tags: [web-captured, draft-review]",
            "prerequisites: []",
            "related: [web-01-compliant-crawling-rag-ingestion]",
            f'source_url: "{canonical_url}"',
            f'fetched_at: "{fetched_at}"',
            f'etag: "{etag or ""}"',
            f'content_sha256: "{content_sha256}"',
            f'summary: "{summary_line or safe_title}"',
            "---",
            "",
            f"# {title}",
            "",
            f"> **溯源与审阅提示**：采集自 `{canonical_url}`（时间 `{fetched_at}`）。请核验内容质量与授权许可后，删除 Frontmatter 中的 `index: false` 并执行 `python rag.py index` 正式纳入本地 RAG 检索。",
            "",
            body_markdown,
            "",
        ]
        return f"{doc_id}.md", "\n".join(frontmatter)

    def fetch_url(self, raw_url: str) -> CrawlRecord:
        canonical = normalize_url(raw_url)
        allowed, robots_delay, deny_reason = self.robots.check(canonical)
        if not allowed:
            return CrawlRecord(url=canonical, status="skipped_robots", reason=deny_reason)

        host = urllib_parse.urlsplit(canonical).netloc
        effective_delay = max(self.min_delay_sec, robots_delay or 0.0)
        cached = self.cache.get(canonical)

        headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1",
        }
        if cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]
        if cached.get("last_modified"):
            headers["If-Modified-Since"] = cached["last_modified"]

        for attempt in range(self.max_retries + 1):
            self._wait_politely(host, effective_delay)
            req = urllib_request.Request(canonical, headers=headers)
            try:
                with self._urlopen(req, timeout=self.timeout_sec) as resp:
                    status_code = int(resp.getcode() or 200)
                    resp_headers = dict(resp.headers.items())
                    raw_bytes = resp.read(2 * 1024 * 1024)
                    charset = resp.headers.get_content_charset() or "utf-8"
                    body_text = raw_bytes.decode(charset, errors="replace")
            except urllib_error.HTTPError as exc:
                status_code = int(exc.code)
                resp_headers = dict(exc.headers.items()) if exc.headers else {}
                if status_code == 304:
                    return CrawlRecord(
                        url=canonical,
                        status="not_modified",
                        http_status=304,
                        output_path=cached.get("output_file"),
                        etag=cached.get("etag"),
                        content_sha256=cached.get("content_sha256"),
                    )
                err_body = ""
                try:
                    err_body = exc.read(16384).decode("utf-8", errors="replace")
                except OSError:
                    err_body = ""

                challenge_reason = detect_access_or_challenge(status_code, resp_headers, err_body)
                if challenge_reason:
                    return CrawlRecord(
                        url=canonical,
                        status="skipped_access_or_challenge",
                        http_status=status_code,
                        reason=f"{challenge_reason}; aborting politely without bypass",
                    )

                if status_code in (429, 503) and attempt < self.max_retries:
                    retry_after = parse_retry_after(resp_headers.get("Retry-After"))
                    backoff = retry_after if retry_after is not None else min(self.max_retry_after_sec, 1.0 * (2**attempt))
                    self._sleep(min(backoff, self.max_retry_after_sec))
                    continue

                return CrawlRecord(
                    url=canonical,
                    status="http_error",
                    http_status=status_code,
                    reason=f"HTTP {status_code}",
                )
            except (urllib_error.URLError, TimeoutError, OSError) as exc:
                return CrawlRecord(url=canonical, status="network_error", reason=str(exc))

            challenge_reason = detect_access_or_challenge(status_code, resp_headers, body_text)
            if challenge_reason:
                return CrawlRecord(
                    url=canonical,
                    status="skipped_access_or_challenge",
                    http_status=status_code,
                    reason=f"{challenge_reason}; aborting politely without bypass",
                )

            title, markdown_body = html_to_rag_markdown(body_text)
            content_sha256 = hashlib.sha256(markdown_body.encode("utf-8")).hexdigest()
            etag = resp_headers.get("ETag") or resp_headers.get("etag")
            last_modified = resp_headers.get("Last-Modified") or resp_headers.get("last-modified")

            filename, draft_doc = self._build_draft_markdown(
                canonical_url=canonical,
                title=title,
                body_markdown=markdown_body,
                etag=etag,
                content_sha256=content_sha256,
            )
            self.out_dir.mkdir(parents=True, exist_ok=True)
            out_path = self.out_dir / filename
            out_path.write_text(draft_doc, encoding="utf-8")

            self.cache.set(
                canonical,
                {
                    "etag": etag or "",
                    "last_modified": last_modified or "",
                    "content_sha256": content_sha256,
                    "output_file": str(out_path),
                    "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                },
            )
            return CrawlRecord(
                url=canonical,
                status="saved",
                http_status=status_code,
                output_path=str(out_path),
                etag=etag,
                content_sha256=content_sha256,
            )

        return CrawlRecord(url=canonical, status="rate_limited", http_status=429, reason="Retry budget exhausted")

    def crawl_urls(self, urls: Iterable[str]) -> List[CrawlRecord]:
        records: List[CrawlRecord] = []
        seen: set[str] = set()
        for raw in urls:
            canonical = normalize_url(raw)
            if canonical in seen:
                continue
            seen.add(canonical)
            records.append(self.fetch_url(canonical))
        return records


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="合规零依赖网页采集与 RAG Markdown 草稿导出模板（遵守 robots.txt、ETag 缓存与速率限制，遇权限/验证码主动中止）"
    )
    parser.add_argument("urls", nargs="+", help="待合规采集的公开 http/https URL 列表")
    parser.add_argument("--out-dir", type=Path, default=Path("./scraped_drafts"), help="草稿 Markdown 输出目录")
    parser.add_argument(
        "--cache-file",
        type=Path,
        default=Path("./scraped_drafts/.crawl_cache.json"),
        help="ETag / Last-Modified 条件缓存 JSON 路径",
    )
    parser.add_argument("--min-delay", type=float, default=1.5, help="同域名最小请求间隔秒数（默认 1.5s）")
    parser.add_argument("--user-agent", type=str, default=DEFAULT_USER_AGENT, help="透明可识别的 User-Agent 标识")
    parser.add_argument("--max-retries", type=int, default=2, help="遇到 429/503 时的最大礼貌退避重试次数")
    parser.add_argument("--timeout", type=float, default=15.0, help="单次请求超时秒数")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    crawler = PoliteCrawler(
        out_dir=args.out_dir,
        cache_path=args.cache_file,
        user_agent=args.user_agent,
        min_delay_sec=args.min_delay,
        timeout_sec=args.timeout,
        max_retries=args.max_retries,
    )
    for rec in crawler.crawl_urls(args.urls):
        print(json.dumps(dataclasses.asdict(rec), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
