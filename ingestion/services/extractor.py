import hashlib
import logging
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import feedparser
import httpx
import trafilatura

from ..models import ArchivedContent, Source


logger = logging.getLogger(__name__)


class ExtractionService:
    @staticmethod
    def generate_sha256(value: str) -> str:
        return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()

    @classmethod
    def canonicalize_url(cls, url: str) -> str:
        parsed = urlparse(url.strip())
        tracking_parameters = {"fbclid", "gclid", "mc_cid", "mc_eid"}
        query = [
            (key, value)
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
            if not key.lower().startswith("utm_")
            and key.lower() not in tracking_parameters
        ]
        path = parsed.path.rstrip("/") or "/"
        return urlunparse((
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            parsed.params,
            urlencode(query, doseq=True),
            "",
        ))

    @classmethod
    def collect_unprocessed_feed_items(cls, source: Source) -> List[Dict[str, Any]]:
        if not source.robots_allowed:
            return []

        parsed = feedparser.parse(source.url)
        if getattr(parsed, "bozo", False):
            logger.warning(
                "Feed parser warning for source=%s: %s",
                source.name,
                getattr(parsed, "bozo_exception", "unknown"),
            )

        fresh_entries = []
        for item in parsed.entries:
            link = getattr(item, "link", None)
            title = getattr(item, "title", None)
            if not link or not title:
                continue

            canonical_url = cls.canonicalize_url(link)
            link_hash = cls.generate_sha256(canonical_url)
            existing = ArchivedContent.objects.filter(url_hash=link_hash).first()
            if existing and existing.raw_extracted_text.strip():
                continue

            fresh_entries.append({
                "title": title.strip(),
                "url": canonical_url,
                "url_hash": link_hash,
            })
        return fresh_entries

    @classmethod
    def extract_main_article_body(cls, url: str) -> Optional[str]:
        headers = {
            "User-Agent": "Knowledge-Curator/1.0 (+respectful automated learning feed)",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                response = client.get(url, headers=headers)
                if response.status_code >= 400:
                    logger.warning(
                        "Article extraction HTTP %s for %s",
                        response.status_code,
                        url,
                    )
                    return None

                text = trafilatura.extract(
                    response.text,
                    include_links=False,
                    include_images=False,
                    favor_precision=True,
                )
                if not text or len(text.strip()) < 200:
                    logger.warning("Article extraction returned insufficient text: %s", url)
                    return None
                return text.strip()
        except httpx.TimeoutException:
            logger.exception("Article extraction timed out: %s", url)
            return None
        except httpx.HTTPError:
            logger.exception("Article extraction HTTP error: %s", url)
            return None
        except Exception:
            logger.exception("Article extraction failed: %s", url)
            return None
