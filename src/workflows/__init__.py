"""
Source-specific capture workflows.
"""

from .facebook_workflow import FacebookWorkflow
from .news_workflow import NewsWorkflow

__all__ = ["FacebookWorkflow", "NewsWorkflow"]
