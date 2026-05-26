import sys
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).parent.parent))

from research_assistant.models import ResearchReport, Source
from research_assistant.exporter import report_to_pdf

# Mock data
report = ResearchReport(
    topic="Test Topic",
    title="Research Report: Test Topic",
    short_summary="This is a test summary.",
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
    print("Attempting to generate PDF...")
    pdf_bytes = report_to_pdf(report)
    print(f"Generated PDF bytes. Length: {len(pdf_bytes)}")
    # Check if the bytes start with the PDF signature
    if pdf_bytes.startswith(b"%PDF"):
        print("Success! Bytes start with %PDF signature.")
    else:
        print("Warning: Bytes do not start with %PDF signature. Content begins with:")
        print(pdf_bytes[:100])
except Exception as e:
    print("CRITICAL ERROR during PDF generation:")
    import traceback
    traceback.print_exc()
