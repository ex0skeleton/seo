from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

SERVICE_NAME = "SEOWiz.LocalVault"


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    label: str
    category: str
    env_hint: str
    free_tier: bool
    description: str


PROVIDER_SPECS: list[ProviderSpec] = [
    ProviderSpec(
        id="google_psi",
        label="PageSpeed Insights / CrUX API",
        category="First-Party (Free)",
        env_hint="Google Cloud API key",
        free_tier=True,
        description="Real-user Core Web Vitals (LCP, INP, CLS) and Lighthouse lab audits.",
    ),
    ProviderSpec(
        id="open_pagerank",
        label="OpenPageRank API",
        category="Authority (Free Tier)",
        env_hint="OpenPageRank key",
        free_tier=True,
        description="Free domain authority scoring (0–10) for domains and competitors.",
    ),
    ProviderSpec(
        id="openai",
        label="OpenAI API",
        category="Cloud LLM / GEO",
        env_hint="sk-...",
        free_tier=False,
        description="Optional cloud LLM for content briefs, meta rewrites, and ChatGPT brand visibility checks.",
    ),
    ProviderSpec(
        id="gemini",
        label="Google Gemini API",
        category="Cloud LLM / GEO",
        env_hint="AIza...",
        free_tier=True,
        description="Optional Gemini model for fast SEO briefs and AI Overview/Gemini brand tracking.",
    ),
    ProviderSpec(
        id="anthropic",
        label="Anthropic Claude API",
        category="Cloud LLM / GEO",
        env_hint="sk-ant-...",
        free_tier=False,
        description="Optional Claude API for deep content audits and high-precision SEO suggestions.",
    ),
    ProviderSpec(
        id="perplexity",
        label="Perplexity API",
        category="AI Search / GEO",
        env_hint="pplx-...",
        free_tier=False,
        description="Optional live citation & brand-mention probing in Perplexity answers.",
    ),
    ProviderSpec(
        id="dataforseo",
        label="DataForSEO (login:password)",
        category="SEO Intelligence (Paid)",
        env_hint="login:password",
        free_tier=False,
        description="Pay-as-you-go global keywords, SERP rank tracking, and live backlink profiles.",
    ),
    ProviderSpec(
        id="serper",
        label="Serper.dev SERP API",
        category="SERP / PAA (Free Tier)",
        env_hint="API key",
        free_tier=True,
        description="Fast Google SERP & People Also Ask tree expansion with generous starter credits.",
    ),
]

VALID_PROVIDER_IDS = {spec.id for spec in PROVIDER_SPECS}


def _vault_backend_name() -> str:
    try:
        kr = keyring.get_keyring()
        return f"{kr.__class__.__module__}.{kr.__class__.__name__}"
    except Exception:
        return "unavailable"


def get_secret(provider_id: str) -> str | None:
    try:
        return keyring.get_password(SERVICE_NAME, provider_id)
    except KeyringError:
        return None


def set_secret(provider_id: str, value: str) -> None:
    if provider_id not in VALID_PROVIDER_IDS:
        raise ValueError(f"Unknown provider id: {provider_id}")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("API key cannot be empty.")
    keyring.set_password(SERVICE_NAME, provider_id, cleaned)


def delete_secret(provider_id: str) -> bool:
    if provider_id not in VALID_PROVIDER_IDS:
        raise ValueError(f"Unknown provider id: {provider_id}")
    try:
        keyring.delete_password(SERVICE_NAME, provider_id)
        return True
    except (PasswordDeleteError, KeyringError):
        return False


def mask_secret(value: str | None) -> str | None:
    if not value:
        return None
    if len(value) <= 6:
        return "•" * len(value)
    return f"{value[:3]}••••••{value[-4:]}"


def list_providers_status() -> dict[str, Any]:
    items = []
    for spec in PROVIDER_SPECS:
        secret = get_secret(spec.id)
        items.append(
            {
                "id": spec.id,
                "label": spec.label,
                "category": spec.category,
                "env_hint": spec.env_hint,
                "free_tier": spec.free_tier,
                "description": spec.description,
                "configured": bool(secret),
                "masked_preview": mask_secret(secret),
            }
        )
    return {
        "vault_backend": _vault_backend_name(),
        "providers": items,
    }
