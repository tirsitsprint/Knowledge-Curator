import hashlib
import httpx
import feedparser
import trafilatura
from typing import List, Dict, Any, Optional
from ..models import Source, ArchivedContent


class ExtractionService:
    @staticmethod
    def generate_sha256(value: str) -> str:
        return hashlib.sha256(value.strip().encode('utf-8')).hexdigest()

    @classmethod
    def collect_unprocessed_feed_items(cls, source: Source) -> List[Dict[str, Any]]:
        parsed = feedparser.parse(source.url)
        fresh_entries = []

        for item in parsed.entries:
            link = getattr(item, 'link', None)
            title = getattr(item, 'title', None)
            if not link or not title:
                continue

            link_hash = cls.generate_sha256(link)
            if ArchivedContent.objects.filter(url_hash=link_hash).exists():
                continue

            fresh_entries.append({
                "title": title,
                "url": link,
                "url_hash": link_hash
            })
        return fresh_entries

    @classmethod
    def extract_main_article_body(cls, url: str) -> Optional[str]:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                res = client.get(url, headers=headers)
                if res.status_code != 200:
                    return None
                return trafilatura.extract(res.text, include_links=False, include_images=False)
        except Exception as error:
            print(f"[Extraction Error] Failed to retrieve {url} -> {str(error)}")
            return None
