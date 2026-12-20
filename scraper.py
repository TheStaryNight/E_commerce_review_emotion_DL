import json
import re
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests

from utils import clean


class ScraperError(Exception):
    pass


class ReviewsUnavailable(ScraperError):
    def __init__(self, message, product_url = None):
        super().__init__(message)
        self.product_url = product_url


TOKO = {'tokopedia.com', 'www.tokopedia.com', 'm.tokopedia.com', 'tokopedia.link', 'tk.tokopedia.com'}
SHOPEE = {'shopee.co.id', 'www.shopee.co.id', 'shp.ee', 'id.shp.ee', 's.shopee.co.id'}
SHORT = {'tokopedia.link', 'tk.tokopedia.com', 'shp.ee', 'id.shp.ee', 's.shopee.co.id'}
BLOCKED = 'The marketplace requires verification or restricts access to this page.'


def shared_url(value):
    links = re.findall(r"""https://[^\s<>"']+""", value, re.I)
    if len(links) != 1:
        raise ScraperError('Enter one HTTPS product link from Tokopedia or Shopee Indonesia.')

    link = links[0].rstrip('.,!)]}')
    parse_url(link)
    return link


def parse_url(url):
    try:
        u = urlsplit(url.strip())
        host = u.hostname
        if u.scheme != 'https' or host not in TOKO | SHOPEE or u.netloc.lower() != host:
            raise ScraperError('Use an HTTPS product link from Tokopedia or Shopee Indonesia.')

        path = u.path.strip('/')
        if not path or '\\' in path or re.search(r'[\x00-\x20]|%2f|%5c|%2e|(?:^|/)\.\.?(?:/|$)', path, re.I):
            raise ScraperError('Copy the full link from the product page.')

        if host in SHORT:
            return 'pendek', path

        if host in SHOPEE:
            match = re.fullmatch(r'(?:(?:universal-link/)?product/(\d+)/(\d+)|[^/]*-i\.(\d+)\.(\d+))', path)
            if not match:
                raise ScraperError('The Shopee link must include the shop and product IDs.')
            return 'Shopee', '/'.join(v for v in match.groups() if v)

        parts = path.split('/')
        if len(parts) == 3 and parts[-1] == 'review':
            parts.pop()

        if len(parts) != 2 or not all(parts) or parts[0] in {'login', 'register', 'search', 'help', 'redirect'}:
            raise ScraperError('The Tokopedia link must include the store name and product identifier.')

        return 'Tokopedia', '/'.join(parts)

    except (TypeError, ValueError, AttributeError) as exc:
        raise ScraperError('Invalid link format.') from exc


class PublicHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.stack = []
        self.items = []
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if tag == 'script' and (props.get('type') or '').lower().split(';')[0].strip() == 'application/ld+json':
            self.stack.append(('script', tag))
        elif props.get('itemprop') == 'reviewBody' and props.get('content'):
            self.items.append(props['content'])
        elif props.get('itemprop') == 'reviewBody' or props.get('data-testid') == 'lblItemUlasan':
            self.stack.append(('text', tag))
        elif tag == 'br' and self.stack:
            self.buffer.append(' ')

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
                elif node.get('@type') == 'Review' and isinstance(node.get('description'), str):
                    items.append(node['description'])
                for field in ('@graph', 'mainEntity', 'review', 'reviews', 'itemReviewed'):
                    if field in node:
                        pending.append(node[field])

    return clean(items, 100)


def open_page(url):
    headers = {
        'User-Agent': 'PRDECT-ReviewDemo/1.0',
        'Accept': 'text/html,application/xhtml+xml',
        'Accept-Language': 'id-ID,id;q=0.9',
        'Cache-Control': 'no-cache'
    }
    for attempt in range(2):
        try:
            response = requests.get(
                url, timeout = (8, 12) if not attempt else (12, 25),
                allow_redirects = False, stream = True, headers = headers
            )
        except requests.Timeout:
            if attempt:
                raise
        else:
            if attempt or response.status_code not in (502, 503, 504) or 'Retry-After' in response.headers:
                return response
            response.close()

        time.sleep(1)


def fetch_reviews(url, limit = 100):
    url = shared_url(url)
    product_url = None
    retried_empty = False
    visited = set()
    try:
        for hop in range(5):
            try:
                platform, product = parse_url(url)
            except ScraperError as exc:
                if not hop:
                    raise
                raise ReviewsUnavailable('The marketplace redirected this link away from the product page.', product_url) from exc

            u = urlsplit(url)
            if platform == 'pendek':
                url = urlunsplit(('https', u.hostname, u.path, u.query, ''))
            elif platform == 'Tokopedia':
                product_url = 'https://www.tokopedia.com/' + product
                review_url = product_url + '/review'
                url = product_url if review_url in visited else review_url
            else:
                product_url = urlunsplit(('https', u.hostname, u.path, '', ''))
                url = product_url

            if url in visited:
                break
            visited.add(url)

            if hop:
                time.sleep(0.6)

            with open_page(url) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers['Location'])
                    continue

                if response.status_code in (401, 403, 429):
                    raise ReviewsUnavailable(BLOCKED, product_url)

                if response.status_code == 404 and platform == 'Tokopedia' and url != product_url:
                    url = product_url
                    continue

                if response.status_code != 200:
                    raise ReviewsUnavailable(f'Page unavailable (HTTP {response.status_code}).', product_url)

                if platform == 'pendek':
                    raise ReviewsUnavailable('This short link did not lead to a product. Copy the full address from your browser.')

                buf = bytearray()
                for part in response.iter_content(32768):
                    buf.extend(part)
                    if len(buf) > 4_000_000:
                        raise ReviewsUnavailable('The page is too large to process.', product_url)

                html = buf.decode('utf-8', errors = 'replace')
                if re.search(r'<title[^>]*>[^<]*(captcha|log[ -]?in|masuk|verifikasi|access denied)', html, re.I):
                    raise ReviewsUnavailable(BLOCKED, product_url)

                texts = public_reviews(html)
                if not texts and platform == 'Tokopedia' and url != product_url:
                    if not retried_empty and 'memerlukan javascript' in html.lower() and 'Ulasan Pembeli' not in html:
                        retried_empty = True
                        visited.remove(url)
                        time.sleep(1)
                        continue
                    url = product_url
                    continue

                if not texts:
                    message = f'The {platform} link is valid, but the public page has no readable review text.'
                    if re.search(r'please enable javascript|memerlukan javascript', html, re.I):
                        message = f'The {platform} link is valid. The page requires JavaScript, so the app could not fetch review text automatically.'
                    raise ReviewsUnavailable(message, product_url)

                return platform, product, texts[:max(1, min(100, limit))]

    except requests.Timeout as exc:
        site = platform if product_url else 'The short link provider'
        stage = 'Connection' if isinstance(exc, requests.ConnectTimeout) else 'Page response'
        raise ReviewsUnavailable(f'{site} did not respond after two attempts. {stage} timed out.', product_url) from exc
    except (requests.RequestException, UnicodeError, RecursionError, ValueError) as exc:
        raise ReviewsUnavailable('The app could not read the marketplace page. Please try again later.', product_url) from exc

    raise ReviewsUnavailable('Too many redirects. Try the full product link.', product_url)
