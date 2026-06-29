"""Admin control plane: unified action registry for dashboard + CLI."""

from . import handlers as _handlers  # noqa: F401 — register actions
from .executor import ActionResult, AdminContext, execute, get_registry
from .ui import render_admin_html

__all__ = ["ActionResult", "AdminContext", "execute", "get_registry", "render_admin_html"]
