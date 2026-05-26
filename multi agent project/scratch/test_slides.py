import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).parent.parent))

from research_assistant.models import ResearchReport, Source
from research_assistant.exporter import report_to_html_slides

# Mock data
report = ResearchReport(
    topic="Test Slides Topic",
    title="Research Report: Test Slides",
    short_summary="This is a test slides summary.",
    key_findings=["Finding 1", "Finding 2"],
    pros=["Pro 1", "Pro 2"],
    cons=["Con 1", "Con 2"],
    evidence_gaps=["Gap 1"],
    conclusion="Test conclusion.",
    sources=[
        Source(title="Source 1", url="https://example.com/1", snippet="Snippet 1", credibility="high"),
        Source(title="Source 2", url="https://example.com/2", snippet="Snippet 2", credibility="medium")
    ],
    further_reading=[
        Source(title="Source 1", url="https://example.com/1", snippet="Snippet 1", credibility="high")
    ]
)

try:
    print("Attempting to generate HTML Slideshow...")
    html_content = report_to_html_slides(report)
    print(f"Generated Slides content. Length: {len(html_content)}")
    if "<!DOCTYPE html>" in html_content and "slide active" in html_content:
        print("Success! HTML is well-structured and contains slides.")
    else:
        print("Warning: HTML structure seems incorrect.")
except Exception as e:
    print("CRITICAL ERROR during Slides generation:")
    import traceback
    traceback.print_exc()
