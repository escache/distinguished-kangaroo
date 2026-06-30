"""Authentication for the dashboard and admin control plane."""

from __future__ import annotations

import hmac
import os
from dataclasses import dataclass, field


@dataclass
class AuthConfig:
    """API-key auth for admin routes."""

    require_auth: bool = False
    api_keys: list[str] = field(default_factory=list)

    @property
    def enabled(self) -> bool:
        return self.require_auth or bool(self.api_keys)

    def authorize(self, headers: dict[str, str]) -> tuple[bool, str]:
        if not self.enabled:
            return True, ""
        token = _extract_token(headers)
        if not token:
            return False, "missing API key (Authorization: Bearer <key> or X-AgentFlow-Key)"
        for key in self.api_keys:
            if hmac.compare_digest(token, key):
                return True, ""
        return False, "invalid API key"


def _extract_token(headers: dict[str, str]) -> str:
    auth = headers.get("Authorization", headers.get("authorization", ""))
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return headers.get("X-AgentFlow-Key", headers.get("x-agentflow-key", "")).strip()


def auth_from_config(cfg) -> AuthConfig:
    """Build auth config from :class:`~agentflow.config.Config`."""
    keys = list(cfg.auth_api_keys)
    env_keys = os.environ.get("AGENTFLOW_API_KEYS", "")
    if env_keys:
        keys.extend(k.strip() for k in env_keys.split(",") if k.strip())
    return AuthConfig(require_auth=cfg.auth_require, api_keys=keys)


def headers_from_handler(handler) -> dict[str, str]:
    return {k: v for k, v in handler.headers.items()}
