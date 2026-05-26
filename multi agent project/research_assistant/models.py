from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Source:
    title: str
    url: str
    snippet: str = ""
    content: str = ""
    summary: str = ""
    credibility: str = "medium"


@dataclass
class VerificationResult:
    verified_findings: list[str]
    weak_claims: list[str]
    evidence_gaps: list[str]
    # Each entry: {"claim": str, "strength": str, "sources": list[int], "remarks": str}
    claims_matrix: list[dict] = field(default_factory=list)


@dataclass
class ResearchReport:
    topic: str
    title: str
    short_summary: str
    key_findings: list[str]
    pros: list[str]
    cons: list[str]
    evidence_gaps: list[str]
    conclusion: str
    sources: list[Source] = field(default_factory=list)
    further_reading: list[Source] = field(default_factory=list)
    # Each entry: {"claim": str, "strength": str, "sources": list[int], "remarks": str}
    claims_matrix: list[dict] = field(default_factory=list)

