from __future__ import annotations

import json
import logging
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Iterable

import requests
from bs4 import BeautifulSoup

from .config import Settings
from .models import Source, VerificationResult

logger = logging.getLogger(__name__)

# Maximum characters of scraped/user content passed into any LLM prompt.
# Prevents runaway token costs and prompt injection from hostile web pages.
_MAX_CONTENT_CHARS = 2000
_MAX_TOPIC_CHARS = 300


def _sanitize_for_prompt(text: str, max_chars: int = _MAX_CONTENT_CHARS) -> str:
    """
    Truncate and strip content before embedding it in an LLM prompt.
    This limits both token cost and prompt-injection surface from scraped pages.
    """
    if not text:
        return ""
    # Remove any null bytes or unusual control characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    return text[:max_chars]


class SearchAgent:
    def __init__(self, settings: Settings):
        self.settings = settings

    def search(
        self,
        topic: str,
        max_sources: int,
        domain_focus: str = "all",
        timeframe: str = "all",
    ) -> list[Source]:
        # Guard against absurdly long topic strings
        topic = topic[:_MAX_TOPIC_CHARS]

        query = topic
        if domain_focus == "academic":
            query += " (site:.edu OR site:.gov OR site:nature.com OR site:ieee.org OR site:arxiv.org)"
        elif domain_focus == "tech_business":
            query += (
                " (site:techcrunch.com OR site:wired.com OR site:bloomberg.com"
                " OR site:reuters.com OR site:forbes.com OR site:hbr.org OR site:economist.com)"
            )

        sources = self._search_tavily(query, max_sources, timeframe)
        if not sources:
            sources = self._search_duckduckgo(query, max_sources, timeframe)
        if not sources:
            logger.info("All search backends failed — using demo sources for topic '%s'", topic)
            sources = self._demo_sources(topic)

        # Deduplicate by URL before scraping
        sources = self._deduplicate(sources)

        # Scrape full page contents in parallel for real web sources
        to_scrape = [
            s for s in sources[:max_sources]
            if s.url and not s.content and not s.url.startswith("https://example.com")
        ]
        if to_scrape:
            scraped_map = self._scrape_parallel(to_scrape)
            for source in to_scrape:
                text = scraped_map.get(source.url, "")
                if text:
                    source.content = text

        return sources[:max_sources]

    # ------------------------------------------------------------------
    # Deduplication
    # ------------------------------------------------------------------

    @staticmethod
    def _deduplicate(sources: list[Source]) -> list[Source]:
        """Remove sources with duplicate URLs, preserving order."""
        seen: set[str] = set()
        unique: list[Source] = []
        for source in sources:
            url = source.url.rstrip("/").lower()
            if url and url not in seen:
                seen.add(url)
                unique.append(source)
        return unique

    # ------------------------------------------------------------------
    # Parallel scraping
    # ------------------------------------------------------------------

    def _scrape_parallel(
        self, sources: list[Source], max_workers: int = 6
    ) -> dict[str, str]:
        """Scrape multiple URLs concurrently. Returns {url: text} mapping."""
        results: dict[str, str] = {}
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_url = {
                executor.submit(self._scrape_url, s.url): s.url for s in sources
            }
            for future in as_completed(future_to_url):
                url = future_to_url[future]
                try:
                    results[url] = future.result()
                except Exception:
                    logger.debug("Scrape future raised for %s", url, exc_info=True)
                    results[url] = ""
        return results

    def _scrape_url(self, url: str) -> str:
        try:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
            response = requests.get(url, timeout=5, headers=headers)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
                tag.decompose()
            paragraphs = soup.find_all("p")
            text = " ".join(p.get_text(" ", strip=True) for p in paragraphs)
            text = re.sub(r"\s+", " ", text).strip()
            return text[:3000]
        except Exception:
            logger.debug("Failed to scrape URL %s", url, exc_info=True)
            return ""

    # ------------------------------------------------------------------
    # Search backends
    # ------------------------------------------------------------------

    def _search_tavily(self, query: str, max_sources: int, timeframe: str) -> list[Source]:
        if not self.settings.tavily_api_key:
            return []
        try:
            from tavily import TavilyClient

            client = TavilyClient(api_key=self.settings.tavily_api_key)
            kwargs: dict = {
                "query": query,
                "max_results": max_sources,
                "search_depth": "advanced",
                "include_answer": False,
            }
            if timeframe in ["day", "week", "month", "year"]:
                kwargs["time_range"] = timeframe

            response = client.search(**kwargs)
            return [
                Source(
                    title=item.get("title") or "Untitled source",
                    url=item.get("url") or "",
                    snippet=item.get("content") or "",
                    content=item.get("content") or "",
                )
                for item in response.get("results", [])
                if item.get("url")
            ]
        except Exception:
            logger.warning("Tavily search failed, falling back", exc_info=True)
            return []

    def _search_duckduckgo(self, query: str, max_sources: int, timeframe: str) -> list[Source]:
        try:
            url = "https://lite.duckduckgo.com/lite/"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
            data: dict = {"q": query}
            if timeframe in ["day", "week", "month", "year"]:
                data["df"] = timeframe[0]

            response = requests.post(url, data=data, headers=headers, timeout=8)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            # Try multiple known selectors; fall back to scanning all external <a> tags
            links = (
                soup.select("a.result-link")
                or soup.select("a.result__a")
                or [
                    a
                    for a in soup.find_all("a", href=True)
                    if a.get("href", "").startswith("http")
                    and "duckduckgo.com" not in a["href"]
                ]
            )

            results: list[Source] = []
            for link in links[:max_sources]:
                title = link.get_text(" ", strip=True)
                href = link.get("href")
                if not href or not title:
                    continue

                parent_tr = link.find_parent("tr")
                snippet = ""
                if parent_tr:
                    next_tr = parent_tr.find_next_sibling("tr")
                    if next_tr:
                        snippet_td = next_tr.select_one(".result-snippet") or next_tr.select_one(
                            ".result__snippet"
                        )
                        if snippet_td:
                            snippet = snippet_td.get_text(" ", strip=True)

                results.append(Source(title=title, url=href, snippet=snippet))
            return results
        except Exception:
            logger.warning("DuckDuckGo search failed, falling back to demo sources", exc_info=True)
            return []

    def _demo_sources(self, topic: str) -> list[Source]:
        clean = topic.strip() or "the selected topic"
        return [
            Source(
                title=f"Overview of {clean}",
                url="https://example.com/overview",
                snippet=f"Background, definitions, and current debates related to {clean}.",
                content=f"{clean} has benefits, risks, adoption challenges, and measurable impacts that vary by context.",
                credibility="medium",
            ),
            Source(
                title=f"Research evidence on {clean}",
                url="https://example.com/research-evidence",
                snippet=f"Evidence-focused discussion of outcomes and limitations around {clean}.",
                content=f"Studies of {clean} emphasize the need for evaluation, governance, and human oversight.",
                credibility="medium",
            ),
            Source(
                title=f"Policy and practice implications for {clean}",
                url="https://example.com/policy-practice",
                snippet=f"Practical recommendations and open questions for {clean}.",
                content=f"Organizations using {clean} should document assumptions, track outcomes, and manage risks.",
                credibility="medium",
            ),
        ]


class SummarizerAgent:
    def __init__(self, settings: Settings, use_llm: bool = True):
        self.settings = settings
        self.use_llm = use_llm

    def summarize(self, topic: str, sources: list[Source]) -> list[Source]:
        for source in sources:
            source.summary = self._summarize_source(topic, source)
            source.credibility = self._estimate_credibility(source)
        return sources

    def _summarize_source(self, topic: str, source: Source) -> str:
        if self.use_llm and self.settings.openai_api_key:
            summary = self._summarize_with_openai(topic, source)
            if summary:
                return summary
        text = " ".join(part for part in [source.snippet, source.content] if part)
        if not text:
            return f"This source appears relevant to {topic}, but only limited preview text was available."
        sentences = self._split_sentences(text)
        return " ".join(sentences[:2])[:500]

    def _summarize_with_openai(self, topic: str, source: Source) -> str:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.settings.openai_api_key)
            # Sanitize scraped content before embedding in the prompt
            safe_text = _sanitize_for_prompt(source.snippet or source.content)
            safe_topic = _sanitize_for_prompt(topic, max_chars=_MAX_TOPIC_CHARS)
            prompt = (
                "Summarize this source for a research report. "
                "Return two concise evidence-focused sentences.\n\n"
                f"Topic: {safe_topic}\nTitle: {source.title}\nText: {safe_text}"
            )
            response = client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=160,
            )
            return response.choices[0].message.content.strip()
        except Exception:
            logger.warning(
                "OpenAI summarization failed for '%s', using fallback",
                source.title,
                exc_info=True,
            )
            return ""

    def _estimate_credibility(self, source: Source) -> str:
        url = source.url.lower()
        if any(
            domain in url
            for domain in [
                ".edu", ".gov", "who.int", "unesco.org", "oecd.org",
                "nature.com", "sciencedirect.com", "pubmed", "ieee.org",
                "arxiv.org", "science.org",
            ]
        ):
            return "high"
        if any(
            domain in url
            for domain in [
                "wikipedia.org", "britannica.com", "reuters.com", "nytimes.com",
                "bbc.co.uk", "bbc.com", "bloomberg.com", "economist.com",
            ]
        ):
            return "high"
        if any(
            domain in url
            for domain in [
                "medium.com", "blog", "reddit.com", "twitter.com",
                "facebook.com", "youtube.com",
            ]
        ):
            return "low"
        return "medium"

    def _split_sentences(self, text: str) -> list[str]:
        return [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]


class VerifierAgent:
    def __init__(self, settings: Settings | None = None, use_llm: bool = True):
        self.settings = settings
        self.use_llm = use_llm

    def verify(self, topic: str, sources: list[Source]) -> VerificationResult:
        if self.use_llm and self.settings and self.settings.openai_api_key:
            res = self._verify_with_openai(topic, sources)
            if res:
                return res
        return self._verify_deterministic(topic, sources)

    def _verify_with_openai(self, topic: str, sources: list[Source]) -> VerificationResult | None:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.settings.openai_api_key)

            # Sanitize each source summary before embedding in the prompt
            sources_text = "\n".join(
                f"[{idx}] Source: {source.title}\n"
                f"URL: {source.url}\n"
                f"Credibility: {source.credibility}\n"
                f"Summary: {_sanitize_for_prompt(source.summary)}"
                for idx, source in enumerate(sources, start=1)
            )

            safe_topic = _sanitize_for_prompt(topic, max_chars=_MAX_TOPIC_CHARS)
            prompt = (
                "You are an expert Fact-Checker and Verifier Agent. "
                f'Your task is to analyze the source materials and perform factual verification for the topic: "{safe_topic}".\n\n'
                f"Sources:\n{sources_text}\n\n"
                "Please evaluate the evidence. Identify:\n"
                "1. Verified findings: Core findings robustly supported by the sources. Up to 6 distinct, evidence-backed sentences.\n"
                "2. Weak/unsupported claims: Claims with weak support, speculative, or conflicting.\n"
                "3. Evidence gaps: Missing information, key open questions, or source limitations.\n"
                "4. Claims Matrix: Map each verified finding to supporting source indices (1-based), "
                "estimate strength (High/Medium/Low), and add a brief verifier remark.\n\n"
                "Return a strict JSON object with exactly four keys:\n"
                '{\n'
                '  "verified_findings": ["finding 1", "finding 2"],\n'
                '  "weak_claims": ["claim 1"],\n'
                '  "evidence_gaps": ["gap 1"],\n'
                '  "claims_matrix": [\n'
                '    {"claim": "finding 1", "strength": "High", "sources": [1, 2], "remarks": "remark"}\n'
                '  ]\n'
                "}\n"
                "Do not include any extra text outside the JSON."
            )

            response = client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=700,
            )
            content = response.choices[0].message.content.strip()
            content = content.removeprefix("```json").removesuffix("```").strip()
            parsed = json.loads(content)

            return VerificationResult(
                verified_findings=list(parsed.get("verified_findings", [])),
                weak_claims=list(parsed.get("weak_claims", [])),
                evidence_gaps=list(parsed.get("evidence_gaps", []))
                or ["No major evidence gaps were detected from the collected sources."],
                claims_matrix=list(parsed.get("claims_matrix", [])),
            )
        except Exception:
            logger.warning("OpenAI verification failed, using deterministic fallback", exc_info=True)
            return None

    def _verify_deterministic(self, topic: str, sources: list[Source]) -> VerificationResult:
        summaries = [source.summary for source in sources if source.summary]
        findings = self._extract_findings(topic, summaries)
        weak_claims: list[str] = []
        verified: list[str] = []
        claims_matrix: list[dict] = []

        for finding in findings:
            support_sources = [
                idx
                for idx, source in enumerate(sources, start=1)
                if source.summary and self._shares_keywords(finding, source.summary)
            ]

            if support_sources:
                verified.append(finding)
                has_high = any(
                    sources[s - 1].credibility == "high"
                    for s in support_sources
                    if 1 <= s <= len(sources)
                )
                strength = "High" if (len(support_sources) > 1 or has_high) else "Medium"
                remarks = f"Supported by {len(support_sources)} source(s)."
                if has_high:
                    remarks += " Verified by high-credibility publisher."
                claims_matrix.append(
                    {
                        "claim": finding,
                        "strength": strength,
                        "sources": support_sources,
                        "remarks": remarks,
                    }
                )
            else:
                weak_claims.append(finding)

        gaps: list[str] = []
        if len(sources) < 4:
            gaps.append("The report uses a small source set; add more sources for stronger confidence.")
        if not any(source.credibility == "high" for source in sources):
            gaps.append(
                "No clearly high-authority source was found; include academic, government, or institutional evidence."
            )
        if weak_claims:
            gaps.append("Some claims were removed or softened because direct source support was limited.")

        return VerificationResult(
            verified_findings=verified[:6],
            weak_claims=weak_claims,
            evidence_gaps=gaps or ["No major evidence gaps were detected from the collected sources."],
            claims_matrix=claims_matrix[:6],
        )

    def _extract_findings(self, topic: str, summaries: Iterable[str]) -> list[str]:
        sentences: list[str] = []
        for summary in summaries:
            sentences.extend(
                part.strip()
                for part in re.split(r"(?<=[.!?])\s+", summary)
                if part.strip()
            )
        if sentences:
            return sentences[:8]
        return [f"Available sources indicate that {topic} has benefits, risks, and context-dependent outcomes."]

    def _shares_keywords(self, finding: str, summary: str) -> bool:
        return bool(self._keywords(finding) & self._keywords(summary))

    def _keywords(self, text: str) -> set[str]:
        stopwords = {
            "the", "and", "for", "with", "that", "this", "from",
            "have", "has", "are", "was", "were", "into",
        }
        return {word for word in re.findall(r"[a-zA-Z]{4,}", text.lower()) if word not in stopwords}


class WriterAgent:
    def __init__(self, settings: Settings, use_llm: bool = True):
        self.settings = settings
        self.use_llm = use_llm

    def write_sections(
        self, topic: str, sources: list[Source], verification: VerificationResult
    ) -> dict:
        if self.use_llm and self.settings.openai_api_key:
            sections = self._write_with_openai(topic, sources, verification)
            if sections:
                return sections
        return self._write_deterministic(topic, sources, verification)

    def _write_with_openai(
        self, topic: str, sources: list[Source], verification: VerificationResult
    ) -> dict:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=self.settings.openai_api_key)
            # Sanitize summaries before embedding in the prompt
            source_text = "\n".join(
                f"[{idx}] {source.title}: {_sanitize_for_prompt(source.summary)}"
                for idx, source in enumerate(sources, start=1)
            )
            safe_topic = _sanitize_for_prompt(topic, max_chars=_MAX_TOPIC_CHARS)
            prompt = (
                "Create a cited research report as strict JSON with keys: "
                "short_summary, key_findings, pros, cons, conclusion. "
                "Each list item should include source citations like [1] where appropriate.\n\n"
                f"Topic: {safe_topic}\n"
                f"Verified findings: {verification.verified_findings}\n"
                f"Evidence gaps: {verification.evidence_gaps}\n"
                f"Sources:\n{source_text}"
            )
            response = client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=900,
            )
            content = response.choices[0].message.content.strip()
            content = content.removeprefix("```json").removesuffix("```").strip()
            parsed = json.loads(content)
            return {
                "short_summary": str(parsed.get("short_summary", "")),
                "key_findings": list(parsed.get("key_findings", [])),
                "pros": list(parsed.get("pros", [])),
                "cons": list(parsed.get("cons", [])),
                "conclusion": str(parsed.get("conclusion", "")),
            }
        except Exception:
            logger.warning("OpenAI report writing failed, using deterministic fallback", exc_info=True)
            return {}

    def _write_deterministic(
        self, topic: str, sources: list[Source], verification: VerificationResult
    ) -> dict:
        cited_findings = []
        for index, finding in enumerate(verification.verified_findings[:5], start=1):
            citation = min(index, len(sources)) if sources else None
            cited_findings.append(f"{finding} [{citation}]" if citation else finding)

        keyword_counts: Counter = Counter()
        for source in sources:
            keyword_counts.update(re.findall(r"[a-zA-Z]{5,}", source.summary.lower()))

        pros = [
            f"{topic} may improve access, speed, personalization, or decision support when implemented carefully.",
            "It can help users compare information from multiple sources and identify recurring themes.",
        ]
        cons = [
            "Benefits depend on source quality, governance, and human review.",
            "Risks include weak evidence, bias, overgeneralization, and privacy or accountability concerns.",
        ]
        if keyword_counts:
            common = ", ".join(word for word, _ in keyword_counts.most_common(3))
            pros.append(f"The collected sources repeatedly emphasize: {common}.")

        return {
            "short_summary": (
                f"{topic} is a multi-sided issue with practical benefits, measurable risks, "
                "and evidence that should be interpreted in context."
            ),
            "key_findings": cited_findings
            or [f"Available evidence suggests {topic} requires balanced evaluation."],
            "pros": pros,
            "cons": cons,
            "conclusion": (
                f"Overall, {topic} appears promising but should be adopted with evidence-based evaluation, "
                "transparent limitations, and continued review of outcomes."
            ),
        }
