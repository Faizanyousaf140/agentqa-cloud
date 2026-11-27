import json
from io import StringIO
from unittest.mock import Mock

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from langchain_core.messages import AIMessage

from apps.ai_engine.generation_provider import ChatProvider
from apps.ai_engine.generation_schemas import FailureOutput, RequirementsOutput
from apps.ai_engine.generation_schemas import TestsOutput as DraftOutput
from apps.ai_engine.management.commands import evaluate_qa
from apps.ai_engine.rule_based import RuleBasedProvider


def test_live_evaluation_rejects_missing_configuration(settings):
    settings.GENERATION_PROVIDER = "rules"
    with pytest.raises(CommandError, match="Set GENERATION_PROVIDER"):
        call_command("evaluate_qa", "--live")


def test_live_evaluation_measures_only_bundled_cases_and_provider_usage(monkeypatch):
    chat = Mock()
    rule_provider = RuleBasedProvider()

    def structured(schema, *, method, include_raw):
        assert method == "json_schema" and include_raw

        def invoke(messages):
            payload = json.loads(messages[-1].content)
            if schema is RequirementsOutput:
                parsed = rule_provider.analyze(payload["document"])
            elif schema is DraftOutput:
                parsed = rule_provider.generate(payload["requirement"], payload["context"])
            else:
                parsed = FailureOutput(
                    category="environment" if payload["status"] == "error" else "inconclusive",
                    evidence=payload["logs"],
                    hypothesis="Review the evidence before attributing a root cause.",
                    next_step="Inspect the runner log.",
                )
            raw = AIMessage(content="", usage_metadata={"input_tokens": 100, "output_tokens": 20, "total_tokens": 120})
            return {"raw": raw, "parsed": parsed, "parsing_error": None}

        return Mock(invoke=invoke)

    chat.with_structured_output.side_effect = structured
    monkeypatch.setattr(evaluate_qa, "configured_model", lambda: ("openai", "fixture-model"))
    monkeypatch.setattr(evaluate_qa, "build_provider", lambda name, model, *, usage: ChatProvider(chat, usage=usage))
    output = StringIO()
    call_command(
        "evaluate_qa", "--live", "--input-usd-per-million", "1", "--output-usd-per-million", "2", stdout=output
    )
    report = json.loads(output.getvalue())
    assert report["annotated_requirements_found"] == 3
    assert report["drafts_validated"] == 2
    assert report["failure_categories_matched"] == 3
    assert report["failure_outputs_grounded"] == 2
    assert (report["remote_requests"], report["remote_requests_with_usage"], report["remote_tokens"]) == (10, 10, 1200)
    assert report["remote_cost_usd"] == "0.0014"
