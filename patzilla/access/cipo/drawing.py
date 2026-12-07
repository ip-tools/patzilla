# -*- coding: utf-8 -*-
# (c) 2014-2016 Andreas Motl, Elmyra UG <andreas.motl@elmyra.de>
import re
import logging
import requests
from bs4 import BeautifulSoup
from starlette.exceptions import HTTPException
from patzilla.util.numbers.common import split_patent_number

log = logging.getLogger(__name__)

cipo_baseurl = 'https://brevets-patents.ic.gc.ca'

CIPO_RATE_LIMIT_PATTERN = re.compile(
    r'\btoo\s+many\s+requests\s*\(\s*error\s+429\s*\)',
    re.IGNORECASE,
)


def check_cipo_rate_limit(response, *, expect_html=False):
    """
    Detect CIPO rate limiting and raise an HTTP 503 error.

    CIPO sometimes responds with HTTP 429, and sometimes with an HTTP 200
    page saying "Too many requests (Error 429)". Both must not be mistaken
    for a missing document or drawing.
    """
    headers = getattr(response, 'headers', None) or {}
    content_type = headers.get('Content-Type') or headers.get('content-type') or ''
    # Without a content type, checking the body is the safest option. Binary
    # payloads such as drawings are ignored when CIPO declares their type.
    is_html = (
        expect_html
        or not content_type
        or (isinstance(content_type, str) and 'text/html' in content_type.lower())
    )

    rate_limited = response.status_code == 429
    if not rate_limited and is_html:
        text = getattr(response, 'text', None)
        if not isinstance(text, (str, bytes)):
            text = getattr(response, 'content', None)
        if isinstance(text, bytes):
            text = text.decode('utf-8', 'replace')
        if isinstance(text, str) and text:
            text = BeautifulSoup(text, 'html.parser').get_text(' ', strip=True)
            rate_limited = bool(CIPO_RATE_LIMIT_PATTERN.search(text))

    if rate_limited:
        raise HTTPException(
            503,
            'CIPO rate limit reached',
            headers={'Cache-Control': 'no-store'},
        )


def raise_cipo_upstream_error(action, response):
    """
    Translate unexpected CIPO responses into an HTTP 503 error.

    A missing document or drawing is signalled by returning `None` from the
    fetch functions, while temporary upstream failures must propagate as
    5xx errors, so callers do not mistake them for empty results.
    """
    message = 'CIPO: {action} failed with HTTP status {status_code}'.format(
        action=action, status_code=response.status_code)
    log.error(message)
    raise HTTPException(503, message, headers={'Cache-Control': 'no-store'})


def fetch_first_drawing(patent):
    log.info('CIPO: Fetching first drawing of "{patent}"'.format(patent=patent))
    drawing_url = get_first_drawing_url(patent)
    if drawing_url:
        log.info('CIPO: Fetching first drawing from "{url}"'.format(url=drawing_url))
        response = requests.get(drawing_url)
        check_cipo_rate_limit(response)
        if response.status_code == 200:
            # v1: convert to tiff
            #return gif_to_tiff(response.content)

            # v2: let upstream infrastructure convert stuff universally
            return response.content
        if response.status_code != 404:
            raise_cipo_upstream_error('Fetching drawing from "{url}"'.format(url=drawing_url), response)
    else:
        log.warning("No content in main document page of '{}'".format(patent))


def fetch_document_index(patent):
    # http://brevets-patents.ic.gc.ca/opic-cipo/cpd/eng/patent/141597/summary.html#cn-cont
    url_tpl = cipo_baseurl + '/opic-cipo/cpd/eng/patent/{number}/summary.html'
    url = url_tpl.format(number=patent['number'])
    log.info('CIPO: Index url is "{}"'.format(url))
    response = requests.get(url)
    check_cipo_rate_limit(response, expect_html=True)
    if response.status_code == 200:
        return response.text
    if response.status_code != 404:
        raise_cipo_upstream_error('Fetching document index from "{url}"'.format(url=url), response)

def fetch_images_index(url):
    response = requests.get(url)
    check_cipo_rate_limit(response, expect_html=True)
    if response.status_code == 200:
        return response.text
    if response.status_code != 404:
        raise_cipo_upstream_error('Fetching images index from "{url}"'.format(url=url), response)

def get_first_drawing_url(patent):

    # A. Industrial designs
    # http://www.ic.gc.ca/cgi-bin/sc_mrksv/cipo/ind-design/getImage.pl?appNum=140249&extension=0&imageType=1&order=1&rotation=0&imageBrand=Application
    if patent['kind'] == 'S':
        url_tpl = 'https://www.ic.gc.ca/cgi-bin/sc_mrksv/cipo/ind-design/getImage.pl?appNum={number}&extension=0&imageType=1&order=1&rotation=0&imageBrand=Application'
        url = url_tpl.format(number=patent['number'])
        return url

    # B. Patents

    # 1. fetch and parse document index page
    document_index_html = fetch_document_index(patent)
    if not document_index_html:
        log.warning('CIPO: No content in document index for "{patent}"'.format(patent=patent))
        return None
    soup = BeautifulSoup(document_index_html, "lxml")
    anchors = soup.find_all('a')

    images_index_url = None
    for anchor in anchors:
        if "Drawings" in str(anchor):
            images_index_url = cipo_baseurl + str(anchor['href'])
            break

    if not images_index_url:
        return None

    # 2. fetch and parse images index page
    images_index_html = fetch_images_index(images_index_url)
    if not images_index_html:
        log.warning('CIPO: No content in images index at "{url}"'.format(url=images_index_url))
        return None
    soup = BeautifulSoup(images_index_html, "lxml")
    # <img src="/opic-cipo/cpd/page/141597_20130713_drawings_page1_scale25_rotate0.gif?page=3&amp;section=drawings&amp;scale=25&amp;rotation=0&amp;type=" alt="Canadian Patent Document 141597. Drawings page. Image 1 of 3" />
    first_drawing_element = soup.find('img', src=re.compile(r'/opic-cipo/cpd/page'))
    if first_drawing_element:
        first_drawing_path = first_drawing_element['src']
        if first_drawing_path:
            return cipo_baseurl + str(first_drawing_path)

    return None


if __name__ == '__main__':

    numbers = [
        'CA141597A'
    ]
    for number in numbers:
        payload = fetch_first_drawing(split_patent_number(number))
        if payload:
            #print "payload length:", len(payload)
            print(payload)
        else:
            print("not found")
