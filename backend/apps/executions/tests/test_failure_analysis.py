from unittest.mock import Mock

import pytest

from apps.ai_engine.generation_schemas import FailureOutput
from apps.executions import analysis


@pytest.mark.parametrize("quote", ["AssertionError: total was 500", "fabricated evidence"])
def test_model_hypothesis_requires_a_verbatim_log_quote(monkeypatch, quote):
    logs = "AssertionError: total was 500"
    provider = analysis.ChatProvider(chat=None)
    provider.analyze_failure = Mock(
        return_value=FailureOutput(
            category="application_bug",
            evidence=quote,
            hypothesis="Shipping may be charged on empty carts.",
            next_step="Inspect the quote logic for an empty cart.",
        )
    )
    monkeypatch.setattr(analysis, "configured_model", lambda: ("openai", "fixture"))
    monkeypatch.setattr(analysis, "build_provider", lambda *args: provider)

    summary = analysis.summarize("failed", logs)
    assert summary["evidence"] == logs
    assert summary["category"] == ("application_bug" if quote == logs else "inconclusive")
    assert summary["provider"] == ("openai" if quote == logs else "rules")
