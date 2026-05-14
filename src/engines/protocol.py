from typing import Protocol, Any, Dict, List
from dataclasses import dataclass


@dataclass
class LayoutRegion:
    """A region detected in the document layout."""
    region_type: str  # e.g., "text", "image", "table", "heading"
    bbox: tuple[float, float, float, float]  # (x1, y1, x2, y2)
    confidence: float
    text: str = ""
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class AnalysisResult:
    """Result from engine analysis."""
    success: bool
    regions: List[LayoutRegion]
    raw_output: Dict[str, Any] = None
    error: str = None

    def __post_init__(self):
        if self.raw_output is None:
            self.raw_output = {}


class EngineProtocol(Protocol):
    """Interface all layout analysis engines must implement."""

    def analyze(self, input_data: bytes | str) -> AnalysisResult:
        """
        Analyze a document and extract layout regions.

        Args:
            input_data: Image bytes or file path

        Returns:
            AnalysisResult with detected regions
        """
        ...

    def validate(self) -> bool:
        """Check if engine is properly configured and ready."""
        ...

    @property
    def name(self) -> str:
        """Engine identifier."""
        ...

    @property
    def version(self) -> str:
        """Engine version."""
        ...
