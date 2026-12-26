"""Offline unit tests for scripts/polite_crawler_template.py using an in-memory HTTP transport."""

from __future__ import annotations

from email.message import Message
import io
from pathlib import Path
import tempfile
import unittest
from urllib import error as urllib_error
from urllib import parse as urllib_parse
from urllib import request as urllib_request

from scripts.polite_crawler_template import PoliteCrawler, html_to_rag_markdown, normalize_url


class _FakeHTTPResponse:
    def __init__(self, status: int, body: bytes, headers: dict[str, str]) -> None:
        self._status = status
        self._buf = io.BytesIO(body)
        msg = Message()
        for k, v in headers.items():
            msg[k] = v
        self.headers = msg

    def getcode(self) -> int:
        return self._status

    def read(self, amt: int = -1) -> bytes:
        return self._buf.read(amt)

    def __enter__(self) -> "_FakeHTTPResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None


def _make_http_error(url: str, code: int, body: bytes, headers: dict[str, str]) -> urllib_error.HTTPError:
    msg = Message()
    for k, v in headers.items():
        msg[k] = v
    return urllib_error.HTTPError(url=url, code=code, msg=f"HTTP {code}", hdrs=msg, fp=io.BytesIO(body))


class _MockTransport:
    def __init__(self) -> None:
        self.robots_status = 200
        self.robots_body = "User-agent: *\nDisallow: /private/\nAllow: /docs/\nCrawl-delay: 2\n"
        self.rate_limit_hits = 0
        self.requests_seen: list[str] = []

    def __call__(self, req: urllib_request.Request, timeout: float = 10.0) -> _FakeHTTPResponse:
        parsed = urllib_parse.urlsplit(req.full_url)
        path = parsed.path
        self.requests_seen.append(path)

        if path == "/robots.txt":
            if self.robots_status == 200:
                return _FakeHTTPResponse(
                    200,
                    self.robots_body.encode("utf-8"),
                    {"Content-Type": "text/plain; charset=utf-8"},
                )
            raise _make_http_error(req.full_url, self.robots_status, b"Error", {})

        if path == "/docs/guide":
            etag = '"v1-guide-etag"'
            if req.get_header("If-none-match") == etag:
                raise _make_http_error(req.full_url, 304, b"", {"ETag": etag})
            body = (
                "<html><head><title>Polite Crawl Guide</title></head><body>"
                "<nav>Ignored Top Nav</nav>"
                "<main><h1>Core Architecture</h1>"
                "<p>Use conditional <code>ETag</code> headers for incremental RAG sync.</p>"
                "<h2>Deduplication</h2><ul><li>SimHash</li><li>MinHash</li></ul>"
                "<pre><code>python rag.py index</code></pre></main>"
                "<footer>Ignored Footer Copyright</footer>"
                "</body></html>"
            )
            return _FakeHTTPResponse(
                200,
                body.encode("utf-8"),
                {"Content-Type": "text/html; charset=utf-8", "ETag": etag},
            )

        if path == "/docs/throttled":
            self.rate_limit_hits += 1
            if self.rate_limit_hits == 1:
                raise _make_http_error(req.full_url, 429, b"Too Many Requests", {"Retry-After": "1"})
            return _FakeHTTPResponse(
                200,
                b"<html><head><title>Recovered</title></head><body><main><p>Recovered politely.</p></main></body></html>",
                {"Content-Type": "text/html; charset=utf-8"},
            )

        if path == "/docs/forbidden":
            raise _make_http_error(req.full_url, 403, b"<html><body>Access Denied</body></html>", {})

        if path == "/docs/challenge":
            return _FakeHTTPResponse(
                200,
                b"<html><body>Please verify you are human via cf-turnstile</body></html>",
                {"Content-Type": "text/html; charset=utf-8"},
            )

        raise _make_http_error(req.full_url, 404, b"Not Found", {})


class TestPoliteCrawlerTemplate(unittest.TestCase):
    def test_url_normalization_strips_tracking_and_fragments(self) -> None:
        raw = "HTTPS://Example.COM:443/docs//guide?utm_source=x&b=2&a=1&fbclid=abc#section-1"
        self.assertEqual(normalize_url(raw), "https://example.com/docs/guide?a=1&b=2")
        with self.assertRaises(ValueError):
            normalize_url("file:///etc/passwd")

    def test_html_to_rag_markdown_strips_boilerplate_and_keeps_structure(self) -> None:
        sample = (
            "<html><head><title>Doc Title</title></head><body>"
            "<nav>Nav Noise</nav><script>alert(1)</script>"
            "<article><h1>Heading One</h1><p>Alpha <code>beta</code>.</p></article>"
            "<footer>Footer Noise</footer></body></html>"
        )
        title, md = html_to_rag_markdown(sample)
        self.assertEqual(title, "Doc Title")
        self.assertIn("# Heading One", md)
        self.assertIn("Alpha `beta`.", md)
        self.assertNotIn("Nav Noise", md)
        self.assertNotIn("Footer Noise", md)
        self.assertNotIn("alert(1)", md)

    def test_end_to_end_compliant_crawl_robots_etag_retry_and_abort_on_challenge(self) -> None:
        transport = _MockTransport()
        base = "https://docs.example.test"
        sleeps: list[float] = []
        now_box = [100.0]

        def fake_clock() -> float:
            return now_box[0]

        def fake_sleep(seconds: float) -> None:
            sleeps.append(seconds)
            now_box[0] += seconds

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "drafts"
            cache_file = Path(tmp) / "cache.json"
            crawler = PoliteCrawler(
                out_dir=out_dir,
                cache_path=cache_file,
                min_delay_sec=0.5,
                sleep_fn=fake_sleep,
                clock_fn=fake_clock,
                urlopen_fn=transport,
            )

            # 1. Disallowed path by robots.txt must never be fetched
            disallowed = crawler.fetch_url(f"{base}/private/secret")
            self.assertEqual(disallowed.status, "skipped_robots")
            self.assertNotIn("/private/secret", transport.requests_seen)

            # 2. Allowed doc saves clean RAG draft Markdown (default index: false)
            first = crawler.fetch_url(f"{base}/docs/guide?utm_source=test#top")
            self.assertEqual(first.status, "saved")
            self.assertEqual(first.http_status, 200)
            self.assertEqual(first.etag, '"v1-guide-etag"')
            self.assertIsNotNone(first.output_path)
            draft_text = Path(first.output_path).read_text(encoding="utf-8")
            self.assertIn("index: false", draft_text)
            self.assertIn("# Core Architecture", draft_text)
            self.assertNotIn("Ignored Top Nav", draft_text)
            self.assertNotIn("Ignored Footer Copyright", draft_text)

            # 3. Second fetch sends If-None-Match, gets 304, and respects robots Crawl-delay=2
            second = crawler.fetch_url(f"{base}/docs/guide")
            self.assertEqual(second.status, "not_modified")
            self.assertEqual(second.http_status, 304)
            self.assertTrue(any(s >= 2.0 for s in sleeps), f"Expected Crawl-delay >= 2.0 in {sleeps}")

            # 4. 429 Retry-After politely retries and recovers
            throttled = crawler.fetch_url(f"{base}/docs/throttled")
            self.assertEqual(throttled.status, "saved")
            self.assertEqual(transport.rate_limit_hits, 2)

            # 5. 403 and interactive CAPTCHA challenge immediately abort without bypassing
            forb = crawler.fetch_url(f"{base}/docs/forbidden")
            self.assertEqual(forb.status, "skipped_access_or_challenge")
            self.assertIsNone(forb.output_path)

            chal = crawler.fetch_url(f"{base}/docs/challenge")
            self.assertEqual(chal.status, "skipped_access_or_challenge")
            self.assertIsNone(chal.output_path)
            self.assertIn("challenge", chal.reason.lower())

            # 6. RFC 9309: 5xx on robots.txt must fail closed
            transport.robots_status = 500
            crawler_fail_closed = PoliteCrawler(
                out_dir=out_dir,
                cache_path=cache_file,
                sleep_fn=fake_sleep,
                clock_fn=fake_clock,
                urlopen_fn=transport,
            )
            blocked_500 = crawler_fail_closed.fetch_url(f"{base}/docs/guide")
            self.assertEqual(blocked_500.status, "skipped_robots")


if __name__ == "__main__":
    unittest.main()
