from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from seowiz.config import get_paths
from seowiz.db import get_conn


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    hf_repo: str
    task: str
    tier: str
    runtime: str
    approx_size_mb: int
    ram_budget_mb: int
    languages: str
    default_selected: bool
    description: str
    milestone: str


MODEL_CATALOG: list[ModelSpec] = [
    ModelSpec(
        id="bge-small-en-v1.5",
        name="BGE Small EN v1.5 (INT8)",
        hf_repo="BAAI/bge-small-en-v1.5",
        task="Semantic Embeddings",
        tier="Tier 1 · Local ONNX",
        runtime="ONNX Runtime INT8 (CPU)",
        approx_size_mb=33,
        ram_budget_mb=120,
        languages="English",
        default_selected=True,
        description="Powers semantic cannibalization detection, keyword clustering, internal-link matching, and low-relevance outlier detection.",
        milestone="M4",
    ),
    ModelSpec(
        id="deberta-v3-xsmall-intent",
        name="DeBERTa v3 xSmall Zero-Shot (INT8)",
        hf_repo="MoritzLaurer/DeBERTa-v3-xsmall-mnli-fever-anli-ling-wanli",
        task="Search Intent Classification",
        tier="Tier 1 · Local ONNX",
        runtime="ONNX Runtime INT8 (CPU)",
        approx_size_mb=85,
        ram_budget_mb=180,
        languages="English",
        default_selected=False,
        description="Classifies keywords into Informational, Commercial, Transactional, Navigational, and Local intents offline.",
        milestone="M4",
    ),
    ModelSpec(
        id="roberta-sentiment-en",
        name="Twitter RoBERTa Sentiment (INT8)",
        hf_repo="cardiffnlp/twitter-roberta-base-sentiment-latest",
        task="Brand & Mention Sentiment",
        tier="Tier 1 · Local ONNX",
        runtime="ONNX Runtime INT8 (CPU)",
        approx_size_mb=120,
        ram_budget_mb=240,
        languages="English",
        default_selected=False,
        description="Scores AI-engine answers, reviews, and brand mentions as Positive, Neutral, or Negative.",
        milestone="M4",
    ),
    ModelSpec(
        id="bert-base-ner",
        name="BERT Base NER (INT8)",
        hf_repo="dslim/bert-base-NER",
        task="Entity SEO Extraction",
        tier="Tier 1 · Local ONNX",
        runtime="ONNX Runtime INT8 (CPU)",
        approx_size_mb=110,
        ram_budget_mb=210,
        languages="English",
        default_selected=False,
        description="Extracts organizations, brands, people, and locations for Entity SEO and Knowledge Graph gap audits.",
        milestone="M4",
    ),
    ModelSpec(
        id="multilingual-e5-small",
        name="Multilingual E5 Small (Optional)",
        hf_repo="intfloat/multilingual-e5-small",
        task="Multilingual Embeddings",
        tier="Tier 1 · Local ONNX",
        runtime="ONNX Runtime INT8 (CPU)",
        approx_size_mb=118,
        ram_budget_mb=220,
        languages="100+ languages",
        default_selected=False,
        description="Optional replacement when auditing non-English sites (Bangla, Hindi, Arabic, Spanish, etc.).",
        milestone="M4",
    ),
    ModelSpec(
        id="qwen2.5-1.5b-instruct-q4",
        name="Qwen 2.5 1.5B Instruct (Q4_K_M)",
        hf_repo="Qwen/Qwen2.5-1.5B-Instruct-GGUF",
        task="Local Text Generation",
        tier="Tier 2 · Optional GGUF",
        runtime="llama.cpp (lazy-loaded)",
        approx_size_mb=1024,
        ram_budget_mb=1500,
        languages="English + Multilingual",
        default_selected=False,
        description="Lightweight CPU-friendly generator for meta titles, descriptions, alt text, and llms.txt drafts. Automatically unloads after batch.",
        milestone="M4",
    ),
    ModelSpec(
        id="qwen2.5-7b-ollama",
        name="Qwen 2.5 7B via Ollama (16+ GB PCs)",
        hf_repo="ollama:qwen2.5:7b",
        task="Local Briefs & Audits",
        tier="Tier 2 · Power PC / Ollama",
        runtime="Ollama local daemon",
        approx_size_mb=4700,
        ram_budget_mb=6000,
        languages="English + Multilingual",
        default_selected=False,
        description="Recommended for teammates on 16–32 GB RAM or GPU workstations for richer local SEO briefs.",
        milestone="M4",
    ),
]


def list_models_status() -> dict[str, Any]:
    paths = get_paths()
    with get_conn(paths) as conn:
        rows = conn.execute("SELECT * FROM ai_models_state").fetchall()
        state_map = {row["model_id"]: dict(row) for row in rows}

    models = []
    for spec in MODEL_CATALOG:
        st = state_map.get(spec.id, {})
        installed = bool(st.get("installed", 0))
        local_dir = paths.models_dir / spec.id
        if not installed and local_dir.exists() and any(local_dir.iterdir()):
            installed = True
        models.append(
            {
                "id": spec.id,
                "name": spec.name,
                "hf_repo": spec.hf_repo,
                "task": spec.task,
                "tier": spec.tier,
                "runtime": spec.runtime,
                "approx_size_mb": spec.approx_size_mb,
                "ram_budget_mb": spec.ram_budget_mb,
                "languages": spec.languages,
                "default_selected": spec.default_selected,
                "description": spec.description,
                "milestone": spec.milestone,
                "installed": installed,
                "size_bytes": st.get("size_bytes", 0),
                "local_path": st.get("local_path"),
            }
        )

    return {
        "models_dir": str(paths.models_dir),
        "models": models,
    }
