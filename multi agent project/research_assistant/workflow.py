from __future__ import annotations

import hashlib
import logging
from typing import Any

from .agents import SearchAgent, SummarizerAgent, VerifierAgent, WriterAgent
from .config import Settings
from .models import ResearchReport

logger = logging.getLogger(__name__)


def _cache_key(topic: str, max_sources: int, domain_focus: str, timeframe: str) -> str:
    """Stable hash key for a given set of research parameters."""
    raw = f"{topic.strip().lower()}|{max_sources}|{domain_focus}|{timeframe}"
    return hashlib.sha256(raw.encode()).hexdigest()


class ResearchWorkflow:
    def __init__(self, settings: Settings, use_llm: bool = True):
        self.search_agent = SearchAgent(settings)
        self.summarizer_agent = SummarizerAgent(settings, use_llm=use_llm)
        self.verifier_agent = VerifierAgent(settings, use_llm=use_llm)
        self.writer_agent = WriterAgent(settings, use_llm=use_llm)
        # In-process cache: {cache_key: ResearchReport}
        # Avoids re-running the full pipeline for identical requests within the same session.
        self._cache: dict[str, ResearchReport] = {}

    def run(
        self,
        topic: str,
        max_sources: int = 5,
        domain_focus: str = "all",
        timeframe: str = "all",
    ):
        """
        Generator that yields progress dicts:
            {"step": str, "message": str, "progress": int, "data": Any}

        Identical requests within the same session are served from an in-process
        cache, skipping all API calls and returning instantly.

        On unrecoverable error, yields a final dict with step="error" and
        re-raises so the caller can decide how to handle it.
        """
        key = _cache_key(topic, max_sources, domain_focus, timeframe)

        # --- Cache hit ---
        if key in self._cache:
            cached = self._cache[key]
            logger.info("Cache hit for topic '%s' — skipping pipeline", topic)
            yield {
                "step": "search_start",
                "message": "Search Agent: loading from cache...",
                "progress": 10,
                "data": None,
            }
            yield {
                "step": "search_done",
                "message": f"Search Agent: loaded {len(cached.sources)} cached sources",
                "progress": 30,
                "data": cached.sources,
            }
            yield {
                "step": "summarize_start",
                "message": "Summarizer Agent: restoring cached summaries...",
                "progress": 40,
                "data": None,
            }
            yield {
                "step": "summarize_done",
                "message": "Summarizer Agent: summaries restored from cache",
                "progress": 60,
                "data": cached.sources,
            }
            yield {
                "step": "verify_start",
                "message": "Verifier Agent: restoring cached verification...",
                "progress": 70,
                "data": None,
            }
            yield {
                "step": "verify_done",
                "message": "Verifier Agent: verification restored from cache",
                "progress": 85,
                "data": None,
            }
            yield {
                "step": "write_start",
                "message": "Writer Agent: restoring cached report...",
                "progress": 90,
                "data": None,
            }
            yield {
                "step": "complete",
                "message": "Writer Agent: report loaded from cache",
                "progress": 100,
                "data": cached,
            }
            return

        # --- Cache miss: run full pipeline ---
        try:
            yield {
                "step": "search_start",
                "message": "Search Agent: formulating query and searching web sources...",
                "progress": 10,
                "data": None,
            }

            sources = self.search_agent.search(
                topic,
                max_sources=max_sources,
                domain_focus=domain_focus,
                timeframe=timeframe,
            )
            yield {
                "step": "search_done",
                "message": f"Search Agent: collected {len(sources)} sources from the web",
                "progress": 30,
                "data": sources,
            }

            yield {
                "step": "summarize_start",
                "message": "Summarizer Agent: reading source text and extracting concise evidence summaries...",
                "progress": 40,
                "data": None,
            }

            summarized_sources = self.summarizer_agent.summarize(topic, sources)
            yield {
                "step": "summarize_done",
                "message": "Summarizer Agent: completed summaries and estimated credibility",
                "progress": 60,
                "data": summarized_sources,
            }

            yield {
                "step": "verify_start",
                "message": "Verifier Agent: cross-referencing claims, analyzing contradictions, and identifying evidence gaps...",
                "progress": 70,
                "data": None,
            }

            verification = self.verifier_agent.verify(topic, summarized_sources)
            yield {
                "step": "verify_done",
                "message": (
                    f"Verifier Agent: completed quality checks "
                    f"(findings verified: {len(verification.verified_findings)}, "
                    f"gaps: {len(verification.evidence_gaps)})"
                ),
                "progress": 85,
                "data": verification,
            }

            yield {
                "step": "write_start",
                "message": "Writer Agent: organizing sections, placing citations, and drafting final report...",
                "progress": 90,
                "data": None,
            }

            sections = self.writer_agent.write_sections(topic, summarized_sources, verification)

            report = ResearchReport(
                topic=topic,
                title=f"Research Report: {topic}",
                short_summary=sections["short_summary"],
                key_findings=sections["key_findings"],
                pros=sections["pros"],
                cons=sections["cons"],
                evidence_gaps=verification.evidence_gaps,
                conclusion=sections["conclusion"],
                sources=summarized_sources,
                further_reading=summarized_sources[:3],
                claims_matrix=verification.claims_matrix,
            )

            # Store in cache for subsequent identical requests
            self._cache[key] = report

            yield {
                "step": "complete",
                "message": "Writer Agent: cited research report finalized successfully",
                "progress": 100,
                "data": report,
            }

        except Exception as exc:
            logger.exception("ResearchWorkflow failed for topic '%s'", topic)
            yield {
                "step": "error",
                "message": f"An error occurred during research: {exc}",
                "progress": 0,
                "data": None,
            }
            raise
