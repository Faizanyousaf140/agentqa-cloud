"""Summarize observed runner evidence and label model suggestions as hypotheses."""

from apps.ai_engine.generation_provider import ChatProvider, ProviderError, build_provider, configured_model


def summarize(status: str, logs: str, *, use_model: bool = True) -> dict:
    if status not in {"failed", "error"}:
        return {}

    lines = [line.strip() for line in logs.splitlines() if line.strip()]
    evidence = next((line for line in lines if "AssertionError" in line), lines[0] if lines else "")[:400]
    analysis = {
        "provider": "rules",
        "category": "environment" if status == "error" else "inconclusive",
        "evidence": evidence,
        "hypothesis": (
            "The runner or test environment could not complete the check."
            if status == "error"
            else "The check failed. Its output alone does not establish the root cause."
        ),
        "next_step": "Review the runner logs and compare the observed result with the approved expectation.",
    }
    if not use_model or not logs:
        return analysis
    try:
        name, model = configured_model()
        provider = build_provider(name, model)
        if isinstance(provider, ChatProvider):
            return summarize_model(status, logs, provider, name) or analysis
    except ProviderError:
        pass
    return analysis


def summarize_model(status: str, logs: str, provider: ChatProvider, name: str) -> dict:
    suggestion = provider.analyze_failure(status, logs[-7500:])
    quote = suggestion.evidence.strip()
    if not 8 <= len(quote) <= 400 or quote not in logs:
        return {}
    return {
        "provider": name,
        "category": suggestion.category,
        "evidence": quote,
        "hypothesis": suggestion.hypothesis[:800],
        "next_step": suggestion.next_step[:800],
    }
