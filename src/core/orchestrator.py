"""
Unified capture orchestrator.
"""

from .models import CaptureRequest, CaptureResult
from .router import resolve_source


class CaptureOrchestrator:
    """
    Route a request to the proper source workflow and execute it.
    """

    def __init__(self, facebook_workflow, news_workflow):
        self.facebook_workflow = facebook_workflow
        self.news_workflow = news_workflow

    def capture(self, request: CaptureRequest) -> CaptureResult:
        source = resolve_source(request.url, request.source)

        if source == "facebook":
            return self.facebook_workflow.capture(request)

        return self.news_workflow.capture(request)
