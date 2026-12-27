from __future__ import annotations

import time

import requests

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (compatible; NewsResearchBot/1.0)"})


def extract_article(url: str, retries: int = 3) -> tuple[str, str]:
    try:
        import trafilatura
    except ImportError as exc:
        raise RuntimeError(
            "Full-text extraction needs the optional dependency. "
            "Install it with: pip install -r requirements-full-text.txt"
        ) from exc

    last_error = ""
    for attempt in range(retries):
        try:
            response = SESSION.get(url, timeout=(10, 25), allow_redirects=True)
            response.raise_for_status()
            text = trafilatura.extract(
                response.text,
                url=response.url,
                include_comments=False,
                include_tables=True,
                favor_precision=True,
            ) or ""
            if len(text.strip()) >= 120:
                return text.strip(), "full_text_extracted"
            last_error = "no_article_text_or_too_short"
        except requests.RequestException as exc:
            last_error = f"http_error:{type(exc).__name__}"
        if attempt < retries - 1:
            time.sleep(1.5 * (attempt + 1))
    return "", last_error or "extract_failed"
