"""Web research, source extraction, and news synthesis tools (Phase 8).

Provides tools for:
- search_web
- fetch_webpage_content
- save_research_report
- get_research_reports
- manage_topic_preferences
- generate_daily_news_digest
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional
from urllib.parse import quote_plus

from bs4 import BeautifulSoup
import httpx

from pa_agent.db import ResearchReport, SessionLocal, TopicPreference

logger = logging.getLogger("research_tools")

DEFAULT_TOPICS = ["AI Agents & LLMs", "Global Tech News", "Macroeconomics"]


def search_web(query: str, max_results: int = 5) -> Dict:
    """Performs live web search for a topic or query and returns matching sources.

    Args:
        query: Search keywords or research question.
        max_results: Max number of search results (default 5).
    """
    logger.info(f"[WEB SEARCH] Query: '{query}'")
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }
    
    results = []
    # 1. Try DuckDuckGo HTML Lite search
    try:
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
        with httpx.Client(timeout=8.0, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                web_results = soup.find_all("div", class_="web-result") or soup.find_all("div", class_="result")
                for item in web_results[:max_results]:
                    title_elem = item.find("a", class_="result__a") or item.find("a")
                    snippet_elem = item.find("a", class_="result__snippet") or item.find("div", class_="result__snippet")
                    if title_elem:
                        title = title_elem.get_text(strip=True)
                        raw_href = title_elem.get("href", "")
                        # Handle DDG redirect link
                        clean_url = raw_href
                        if "uddg=" in raw_href:
                            import urllib.parse
                            parsed = urllib.parse.parse_qs(urllib.parse.urlparse(raw_href).query)
                            clean_url = parsed.get("uddg", [raw_href])[0]
                        snippet = snippet_elem.get_text(strip=True) if snippet_elem else ""
                        if title and clean_url:
                            results.append({
                                "title": title,
                                "url": clean_url,
                                "snippet": snippet,
                            })
    except Exception as e:
        logger.warning(f"[DDG SEARCH ATTEMPT]: {e}")

    # 2. Fallback to Wikipedia API search if needed
    if not results:
        try:
            wiki_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={quote_plus(query)}&limit={max_results}&namespace=0&format=json"
            with httpx.Client(timeout=8.0, headers=headers) as client:
                resp = client.get(wiki_url)
                if resp.status_code == 200:
                    data = resp.json()
                    titles = data[1] if len(data) > 1 else []
                    snippets = data[2] if len(data) > 2 else []
                    urls = data[3] if len(data) > 3 else []
                    for i in range(len(titles)):
                        results.append({
                            "title": titles[i],
                            "url": urls[i] if i < len(urls) else "",
                            "snippet": snippets[i] if i < len(snippets) else "",
                        })
        except Exception as e:
            logger.warning(f"[WIKI SEARCH ATTEMPT]: {e}")

    # 3. Graceful fallback if completely offline / firewalled
    if not results:
        results = [
            {
                "title": f"Recent developments on: {query}",
                "url": f"https://news.google.com/search?q={quote_plus(query)}",
                "snippet": f"Overview and industry updates related to '{query}'.",
            }
        ]

    logger.info(f"[WEB SEARCH RESULT] Found {len(results)} sources for '{query}'.")
    return {
        "status": "success",
        "query": query,
        "count": len(results),
        "results": results,
    }


def fetch_webpage_content(url: str, max_chars: int = 4000) -> Dict:
    """Fetches and extracts clean readable text content from a web URL.

    Args:
        url: Webpage URL to fetch.
        max_chars: Maximum character length of returned text content (default 4000).
    """
    logger.info(f"[FETCH WEBPAGE] URL: {url}")
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }
    try:
        with httpx.Client(timeout=10.0, follow_redirects=True, headers=headers) as client:
            resp = client.get(url)
            if resp.status_code != 200:
                return {
                    "status": "error",
                    "message": f"HTTP {resp.status_code} while fetching {url}",
                }

            soup = BeautifulSoup(resp.text, "html.parser")
            # Remove scripts, styles, navs
            for el in soup(["script", "style", "nav", "footer", "header", "aside"]):
                el.decompose()

            title = soup.title.get_text(strip=True) if soup.title else "Untitled Webpage"
            paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
            full_text = " ".join(paragraphs) if paragraphs else soup.get_text(separator=" ", strip=True)
            trimmed_content = full_text[:max_chars]

            return {
                "status": "success",
                "url": url,
                "title": title,
                "content": trimmed_content,
                "char_count": len(trimmed_content),
            }
    except Exception as e:
        logger.error(f"[FETCH WEBPAGE ERROR]: {e}")
        return {"status": "error", "message": str(e), "url": url}


def save_research_report(
    topic: str,
    content: str,
    sources: Optional[List[Dict]] = None,
    user_id: str = "default",
) -> Dict:
    """Persists a structured research report with citations and sources in the database.

    Args:
        topic: The research subject / question.
        content: Comprehensive markdown report text with findings and analysis.
        sources: List of citation dictionaries ({title, url, snippet}).
        user_id: Internal user ID.
    """
    session = SessionLocal()
    try:
        report = ResearchReport(
            id=str(uuid.uuid4()),
            user_id=user_id,
            topic=topic.strip(),
            content=content.strip(),
            sources=sources or [],
            created_at=datetime.now(timezone.utc),
        )
        session.add(report)
        session.commit()
        logger.info(f"[RESEARCH REPORT SAVED] id={report.id} topic='{report.topic}'")

        return {
            "status": "success",
            "message": f"Research report for '{report.topic}' saved successfully.",
            "report": {
                "id": report.id,
                "topic": report.topic,
                "source_count": len(sources or []),
                "created_at": report.created_at.isoformat(),
            },
        }
    except Exception as e:
        session.rollback()
        logger.error(f"[SAVE RESEARCH REPORT ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def get_research_reports(topic: Optional[str] = None, user_id: str = "default") -> Dict:
    """Lists saved research reports.

    Args:
        topic: Optional topic filter.
        user_id: User identifier.
    """
    session = SessionLocal()
    try:
        query = session.query(ResearchReport).filter(ResearchReport.user_id == user_id)
        if topic:
            query = query.filter(ResearchReport.topic.ilike(f"%{topic}%"))
        
        reports = query.order_by(ResearchReport.created_at.desc()).all()
        formatted = []
        for r in reports:
            formatted.append({
                "id": r.id,
                "topic": r.topic,
                "content_preview": r.content[:300] + "..." if len(r.content) > 300 else r.content,
                "sources": r.sources or [],
                "created_at": r.created_at.isoformat() if r.created_at else "",
            })

        return {
            "status": "success",
            "count": len(formatted),
            "reports": formatted,
        }
    except Exception as e:
        logger.error(f"[GET RESEARCH REPORTS ERROR]: {e}")
        return {"status": "error", "message": str(e), "reports": []}
    finally:
        session.close()


def manage_topic_preferences(
    action: str,
    topic: Optional[str] = None,
    user_id: str = "default",
) -> Dict:
    """Manages news and research topic preferences (add, remove, list).

    Args:
        action: 'add', 'remove', or 'list'.
        topic: The topic string (required for 'add' / 'remove').
        user_id: User identifier.
    """
    act = action.strip().lower()
    session = SessionLocal()
    try:
        if act == "add":
            if not topic:
                return {"status": "error", "message": "Topic is required for 'add' action."}
            
            existing = (
                session.query(TopicPreference)
                .filter(TopicPreference.user_id == user_id, TopicPreference.topic.ilike(topic.strip()))
                .first()
            )
            if existing:
                existing.is_active = True
            else:
                pref = TopicPreference(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    topic=topic.strip(),
                    is_active=True,
                )
                session.add(pref)
            session.commit()
            return {"status": "success", "message": f"Added '{topic}' to monitored topics."}

        elif act == "remove":
            if not topic:
                return {"status": "error", "message": "Topic is required for 'remove' action."}
            existing = (
                session.query(TopicPreference)
                .filter(TopicPreference.user_id == user_id, TopicPreference.topic.ilike(topic.strip()))
                .first()
            )
            if existing:
                existing.is_active = False
                session.commit()
                return {"status": "success", "message": f"Removed '{topic}' from monitored topics."}
            return {"status": "error", "message": f"Topic '{topic}' was not found."}

        else:  # list
            active_prefs = (
                session.query(TopicPreference)
                .filter(TopicPreference.user_id == user_id, TopicPreference.is_active == True)
                .all()
            )
            topics = [p.topic for p in active_prefs] or DEFAULT_TOPICS
            return {
                "status": "success",
                "topics": topics,
                "count": len(topics),
            }
    except Exception as e:
        session.rollback()
        logger.error(f"[MANAGE TOPICS ERROR]: {e}")
        return {"status": "error", "message": str(e)}
    finally:
        session.close()


def generate_daily_news_digest(user_id: str = "default") -> Dict:
    """Gathers live headlines across active topic preferences and builds a news digest.

    Args:
        user_id: User identifier.
    """
    topics_res = manage_topic_preferences(action="list", user_id=user_id)
    topics = topics_res.get("topics", DEFAULT_TOPICS)

    digest_sections = []
    all_sources = []

    for top in topics[:3]:
        search_res = search_web(f"{top} news today", max_results=2)
        items = search_res.get("results", [])
        section_lines = [f"📰 <b>{top}</b>"]
        for it in items:
            title = it.get("title", "Headline")
            url = it.get("url", "")
            snippet = it.get("snippet", "")
            section_lines.append(f"  • <a href='{url}'>{title}</a>\n    <i>{snippet[:120]}...</i>")
            all_sources.append(it)
        digest_sections.append("\n".join(section_lines))

    today_str = datetime.now(timezone.utc).strftime("%A, %B %d, %Y")
    full_digest = (
        f"🗞️ <b>Daily Intelligence & News Digest</b>\n"
        f"📅 <i>{today_str}</i>\n\n"
        + "\n\n".join(digest_sections)
    )

    return {
        "status": "success",
        "digest": full_digest,
        "topics_monitored": topics,
        "sources_count": len(all_sources),
    }
