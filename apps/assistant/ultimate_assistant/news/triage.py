"""Non-authoritative triage, regex categorizer, and entity extraction.
Modeled after FlowFuse's news_triage.py with rules tailored for AI developments.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Set, Tuple

from .store import NewsStore

# Fast rule patterns for AI domain classification
RULE_PATTERNS: Dict[str, re.Pattern[str]] = {
    "model_release": re.compile(
        r"\b(announc(?:es|ing)|introduc(?:es|ing)|launch(?:es|ed)?|unveil(?:s|ed)?|release[sd]?)\b"
        r".{0,40}\b(model|weights|checkpoint|parameter|parameters|moe|gpt|claude|gemini|llama|mistral|deepseek|qwen)\b",
        re.I,
    ),
    "open_weights": re.compile(
        r"\b(open[- ]weights?|open[- ]source|gguf|hf repo|huggingface\.co|weights available|ollama|vllm|sglang)\b",
        re.I,
    ),
    "reasoning_and_agents": re.compile(
        r"\b(reasoning|chain[- ]of[- ]thought|cot|system[- ]2|agentic|autonomous agent|mcp|model context protocol|tool use|function calling)\b",
        re.I,
    ),
    "benchmark_or_eval": re.compile(
        r"\b(benchmark|eval|evaluation|leaderboard|swe[- ]bench|humaneval|mmlu|gsm8k|arena|elo rating)\b",
        re.I,
    ),
    "compute_and_hardware": re.compile(
        r"\b(gpu|h100|b200|blackwell|tpu|cluster|data[- ]center|gigawatt|compute|nvidia|amd|chips)\b",
        re.I,
    ),
    "safety_and_regulation": re.compile(
        r"\b(safety|alignment|red team(?:ing)?|copyright|fair use|ftc|eu ai act|lawsuit|ban|policy|governance|watermark)\b",
        re.I,
    ),
    "industry_and_partnerships": re.compile(
        r"\b(funding|raised|valuation|partnership|deal|enterprise|acquisition|acquired|ipo)\b",
        re.I,
    ),
    "research_paper": re.compile(
        r"\b(paper|arxiv|pre[- ]print|novel architecture|transformer|diffusion|state space model|mamba)\b",
        re.I,
    ),
}

# Major entities in frontier AI
ENTITY_PATTERNS: Dict[str, re.Pattern[str]] = {
    "OpenAI": re.compile(r"\b(OpenAI|ChatGPT|GPT-4|GPT-5|o1|o3|Sora)\b", re.I),
    "Anthropic": re.compile(r"\b(Anthropic|Claude|Sonnet|Opus|Haiku)\b", re.I),
    "Google DeepMind": re.compile(r"\b(DeepMind|Google AI|Gemini|Gemma|AlphaFold|AlphaProof)\b", re.I),
    "Meta AI": re.compile(r"\b(Meta AI|FAIR|Llama|Llama-3|Zuckerberg)\b", re.I),
    "Mistral AI": re.compile(r"\b(Mistral|Mixtral|Codestral|Pixtral|Le Chat)\b", re.I),
    "Hugging Face": re.compile(r"\b(Hugging Face|HuggingFace|Transformers|Diffusers)\b", re.I),
    "NVIDIA": re.compile(r"\b(NVIDIA|Jensen|Blackwell|Hopper|CUDA|NeMo)\b", re.I),
    "Microsoft": re.compile(r"\b(Microsoft|Copilot|Azure AI|Phi-3|Phi-4)\b", re.I),
    "Apple": re.compile(r"\b(Apple Intelligence|Apple AI|Ferret)\b", re.I),
    "DeepSeek": re.compile(r"\b(DeepSeek|DeepSeek-V2|DeepSeek-Coder)\b", re.I),
    "xAI": re.compile(r"\b(xAI|Grok|Elon Musk)\b", re.I),
    "Ollama / Local LLM": re.compile(r"\b(Ollama|LocalLLaMA|GGUF|llama\.cpp)\b", re.I),
}


def classify_text(text: str) -> Tuple[List[str], List[str]]:
    categories: List[str] = []
    entities: List[str] = []

    for cat_name, pattern in RULE_PATTERNS.items():
        if pattern.search(text):
            categories.append(cat_name)

    for entity_name, pattern in ENTITY_PATTERNS.items():
        if pattern.search(text):
            entities.append(entity_name)

    return categories, entities


def calculate_score(item: Dict[str, Any], categories: List[str], entities: List[str]) -> float:
    score = 1.0

    # Boost primary sources (frontier labs directly)
    if item.get("tier") == "primary":
        score += 3.0
    elif item.get("tier") == "ecosystem":
        score += 1.5

    # Category weights
    if "model_release" in categories:
        score += 3.0
    if "open_weights" in categories:
        score += 2.0
    if "reasoning_and_agents" in categories:
        score += 2.0
    if "benchmark_or_eval" in categories:
        score += 1.0

    # Entity weight
    if entities:
        score += 1.0

    # Community signals (e.g. Hugging Face paper upvotes)
    upvotes = item.get("metadata", {}).get("upvotes", 0)
    if upvotes:
        score += min(float(upvotes) * 0.5, 3.0)

    return round(score, 2)


def triage_item(item: Dict[str, Any]) -> Tuple[List[str], List[str], float]:
    content = f"{item['title']} {item.get('summary', '')}"
    categories, entities = classify_text(content)

    # If item has a default entity from its source (e.g., Anthropic or OpenAI), include it
    if item.get("entity") and item["entity"] not in entities:
        entities.append(item["entity"])

    score = calculate_score(item, categories, entities)
    return categories, entities, score


def triage_news_items(store: NewsStore, limit: int = 500) -> int:
    untriaged = store.get_untriaged_items(limit=limit)
    for item in untriaged:
        cats, ents, score = triage_item(item)
        store.update_triage(item["id"], cats, ents, score)
    return len(untriaged)
