import json
import re
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests

from utils import clean


class ScraperError(Exception):
    pass


TOKO = {'tokopedia.com', 'www.tokopedia.com', 'm.tokopedia.com', 'tokopedia.link', 'tk.tokopedia.com'}
SHOPEE = {'shopee.co.id', 'www.shopee.co.id', 'shp.ee', 's.shopee.co.id'}
SHORT = {'tokopedia.link', 'tk.tokopedia.com', 'shp.ee', 's.shopee.co.id'}
BLOCKED = 'Ulasan publik tidak terbaca. Coba Tempel ulasan atau Unggah CSV.'


def parse_url(url):
    try:
        u = urlsplit(url.strip())
        host = u.hostname
        if u.scheme != 'https' or host not in TOKO | SHOPEE or u.netloc.lower() != host:
            raise ScraperError('Gunakan tautan HTTPS produk Tokopedia atau Shopee Indonesia.')

        path = u.path.strip('/')
        if not path or '\\' in path or re.search(r'[\x00-\x20]|%2f|%5c|%2e|(?:^|/)\.\.?(?:/|$)', path, re.I):
            raise ScraperError('Salin tautan lengkap dari halaman produk.')

        if host in SHORT:
            return 'pendek', path

        if host in SHOPEE:
            match = re.fullmatch(r'(?:product/(\d+)/(\d+)|[^/]*-i\.(\d+)\.(\d+))', path)
            if not match:
                raise ScraperError('Tautan Shopee perlu memuat ID toko dan produk.')
            return 'Shopee', '/'.join(v for v in match.groups() if v)

        parts = path.split('/')
        if len(parts) == 3 and parts[-1] == 'review':
            parts.pop()

        if len(parts) != 2 or not all(parts) or parts[0] in {'login', 'register', 'search', 'help', 'redirect'}:
            raise ScraperError('Tautan Tokopedia perlu memuat nama toko dan kode produk.')

        return 'Tokopedia', '/'.join(parts)

    except (TypeError, ValueError, AttributeError) as exc:
        raise ScraperError('Format tautan tidak valid.') from exc


class PublicHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.stack = []
        self.items = []
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == 'script' and props.get('type', '').lower() == 'application/ld+json':
            self.stack.append(('script', tag))
        elif props.get('itemprop') == 'reviewBody':
            self.stack.append(('text', tag))

    def handle_data(self, data):
        if self.stack:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if self.stack and self.stack[-1][1] == tag:
            kind, _ = self.stack.pop()
            (self.scripts if kind == 'script' else self.items).append(''.join(self.buffer))
            self.buffer = []


def public_reviews(html):
    parser = PublicHTML()
    parser.feed(html)
    items = list(parser.items)

    for raw in parser.scripts:
        try:
            pending = [json.loads(raw)]
        except (ValueError, RecursionError):
            continue

        while pending:
            node = pending.pop()
            if isinstance(node, list):
                pending.extend(reversed(node))
            if isinstance(node, dict):
                if isinstance(node.get('reviewBody'), str):
                    items.append(node['reviewBody'])
                for field in ('@graph', 'mainEntity', 'review', 'reviews', 'itemReviewed'):
                    if field in node:
                        pending.append(node[field])

    return clean(items, 100)


def tokopedia(html):
    return public_reviews(html)


def shopee(html):
    return public_reviews(html)


def fetch_reviews(url, limit = 100):
    url = url.strip()
    try:
        for hop in range(5):
            platform, product = parse_url(url)
            u = urlsplit(url)
            query = u.query if platform == 'pendek' else ''
            url = urlunsplit(('https', u.hostname, u.path, query, ''))

            if hop:
                time.sleep(0.6)

            with requests.get(
                url, timeout = 10, allow_redirects = False, stream = True,
                headers = {'User-Agent': 'PRDECT-ReviewDemo/1.0', 'Accept': 'text/html'}
            ) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers['Location'])
                    continue

                if response.status_code != 200 or platform == 'pendek':
                    raise ScraperError(BLOCKED)

                buf = bytearray()
                for part in response.iter_content(32768):
                    buf.extend(part)
                    if len(buf) > 4_000_000:
                        raise ScraperError(BLOCKED)

                html = buf.decode('utf-8', errors = 'replace')
                if re.search(r'<title[^>]*>[^<]*(captcha|log[ -]?in|verifikasi|access denied)', html, re.I):
                    raise ScraperError(BLOCKED)

                adapter = {'Tokopedia': tokopedia, 'Shopee': shopee}[platform]
                texts = adapter(html)
                if not texts:
                    raise ScraperError(BLOCKED)

                return platform, product, texts[:max(1, min(100, limit))]

    except (requests.RequestException, UnicodeError, RecursionError) as exc:
        raise ScraperError(BLOCKED) from exc

    raise ScraperError(BLOCKED)
