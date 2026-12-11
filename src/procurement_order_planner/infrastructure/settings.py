"""Environment-driven settings. No secrets in code; the MVP-core needs none of these."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    catalog_dir: str = "data"
    token_cap: int = 16_000
    # LiteLLM gateway (NL extraction + explanation).
    litellm_base_url: str | None = None
    litellm_api_key: str | None = None
    litellm_model_tier: str = "tier-premium"  # anthropic/sonnet via the gateway
    langfuse_enabled: bool = False
    # Odoo (live data-port, Phase-2 PO write) over XML-RPC. The agent authenticates as an
    # Odoo user / API key in a least-privilege group (an Authentik-governed identity; AD8/AD13/AD14).
    odoo_url: str | None = None
    odoo_db: str | None = None
    odoo_username: str | None = None
    odoo_password: str | None = None  # a password or an Odoo API key


def load_settings() -> Settings:
    return Settings(
        catalog_dir=os.getenv("CATALOG_DIR", "data"),
        token_cap=int(os.getenv("PROCUREMENT_TOKEN_CAP", "16000")),
        litellm_base_url=os.getenv("LITELLM_BASE_URL") or None,
        litellm_api_key=os.getenv("LITELLM_API_KEY") or None,
        litellm_model_tier=os.getenv("LITELLM_MODEL_TIER", "tier-premium"),
        langfuse_enabled=bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")),
        odoo_url=os.getenv("ODOO_URL") or None,
        odoo_db=os.getenv("ODOO_DB") or None,
        odoo_username=os.getenv("ODOO_USERNAME") or None,
        odoo_password=os.getenv("ODOO_PASSWORD") or None,
    )
