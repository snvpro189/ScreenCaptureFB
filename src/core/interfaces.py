"""
Workflow interface contracts.
"""

from abc import ABC, abstractmethod

from .models import CaptureRequest, CaptureResult


class CaptureWorkflow(ABC):
    """
    Base workflow interface for a source-specific capture pipeline.
    """

    @abstractmethod
    def capture(self, request: CaptureRequest) -> CaptureResult:
        """
        Execute capture and return unified result.
        """

    @abstractmethod
    def name(self) -> str:
        """
        Return workflow source name (facebook/news).
        """
