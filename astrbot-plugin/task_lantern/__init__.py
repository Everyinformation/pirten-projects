"""Task Lantern core package."""

from .models import Task, TaskStatus, Workspace, ValidationError
from .service import TaskService

__all__ = ["Task", "TaskStatus", "TaskService", "ValidationError", "Workspace"]

__version__ = "1.0.0"
