import json
from argparse import ArgumentTypeError
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError

from apps.ai_engine.generation_provider import (
    ChatProvider,
    ProviderError,
    ProviderUsage,
    build_provider,
    configured_model,
)
from apps.ai_engine.workflows import analysis_graph, generation_graph
from apps.executions.analysis import summarize, summarize_model

DATASET = Path(__file__).resolve().parents[2] / "fixtures/qa_evaluation.json"


def rate(value: str) -> Decimal:
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ArgumentTypeError("Enter a non-negative USD rate.") from exc
    if not amount.is_finite() or amount < 0:
        raise ArgumentTypeError("Enter a non-negative USD rate.")
    return amount


class Command(BaseCommand):
    help = "Measure requirements, drafts, and failure analysis on the bundled QA corpus."

    def add_arguments(self, parser):
        parser.add_argument("--live", action="store_true", help="Use the configured paid model on bundled fixtures.")
        parser.add_argument("--input-usd-per-million", type=rate)
        parser.add_argument("--output-usd-per-million", type=rate)

    def handle(self, *args, **options):
        corpus = json.loads(DATASET.read_text(encoding="utf-8"))
        usage = ProviderUsage()
        name, model = "rules", "rules-v1"
        input_rate = options["input_usd_per_million"]
        output_rate = options["output_usd_per_million"]
        if (input_rate is None) != (output_rate is None) or (input_rate is not None and not options["live"]):
            raise CommandError("Provide both token rates with --live to estimate the cost.")

        counts = {
            "documents": len(corpus["documents"]),
            "annotated_requirements": 0,
            "requirements_extracted": 0,
            "requirements_discarded": 0,
            "annotated_requirements_found": 0,
            "requirements_with_exact_evidence": 0,
            "requirements_with_matching_annotations": 0,
            "annotated_requirements_eligible_for_drafts": 0,
            "annotated_requirements_with_drafts": 0,
            "drafts_proposed": 0,
            "drafts_validated": 0,
            "failure_examples": len(corpus["failures"]),
            "failure_categories_matched": 0,
            "failure_outputs_grounded": 0,
            "application_bug_claims": 0,
        }
        try:
            if options["live"]:
                name, model = configured_model()
                if name == "rules":
                    raise CommandError("Set GENERATION_PROVIDER to openai or anthropic and configure its API key.")
            provider = build_provider(name, model, usage=usage)
            for item in corpus["documents"]:
                evaluate_document(item, counts, provider, name, model)

            for item in corpus["failures"]:
                status, logs = item["status"], item["logs"]
                if isinstance(provider, ChatProvider):
                    summary = summarize_model(status, logs, provider, name) if status in {"failed", "error"} else {}
                else:
                    summary = summarize(status, logs, use_model=False)
                counts["failure_categories_matched"] += summary.get("category") == item["category"]
                quote = summary.get("evidence")
                counts["failure_outputs_grounded"] += bool(quote and quote in logs)
                counts["application_bug_claims"] += (
                    summary.get("category") == "application_bug" and item["category"] != "application_bug"
                )
        except ProviderError as exc:
            raise CommandError(f"Evaluation stopped after {usage.requests} model requests. {exc}") from None

        usage_complete = usage.requests == usage.reported_requests
        cost = None if options["live"] else 0
        if input_rate is not None and usage_complete:
            cost = str((usage.input_tokens * input_rate + usage.output_tokens * output_rate) / 1_000_000)
        self.stdout.write(
            json.dumps(
                {
                    "dataset": corpus["version"],
                    "provider": name,
                    "model": model,
                    **counts,
                    "remote_requests": usage.requests,
                    "remote_requests_with_usage": usage.reported_requests,
                    "remote_input_tokens": usage.input_tokens if usage_complete else None,
                    "remote_output_tokens": usage.output_tokens if usage_complete else None,
                    "remote_tokens": usage.input_tokens + usage.output_tokens if usage_complete else None,
                    "remote_cost_usd": cost,
                },
                indent=2,
            )
        )
        if not options["live"] and (
            counts["requirements_with_exact_evidence"] != counts["requirements_extracted"]
            or counts["requirements_extracted"] == 0
            or counts["drafts_validated"] == 0
            or counts["drafts_proposed"] != counts["drafts_validated"]
            or counts["failure_categories_matched"] != counts["failure_examples"]
            or counts["application_bug_claims"]
        ):
            raise CommandError("The offline QA workflow failed an evidence, validation, or triage check.")


def evaluate_document(item, counts, provider, name, model):
    text = item["text"]
    expected = item["requirements"]
    document = SimpleNamespace(extracted_text=text, project=None)
    run = SimpleNamespace(document=document, provider=name, model=model)
    result = analysis_graph(run, provider=provider).compile().invoke({"passage_ids": []})
    extracted = result["accepted"]
    counts["requirements_discarded"] += result["discarded"]
    counts["requirements_extracted"] += len(extracted)
    counts["annotated_requirements"] += len(expected)
    counts["annotated_requirements_eligible_for_drafts"] += sum(row["draftable"] for row in expected)
    matched = set()
    for row in extracted:
        counts["requirements_with_exact_evidence"] += text[row["char_start"] : row["char_end"]] == row["source_quote"]
        annotation = next(
            (value for value in expected if value["quote"] in row["source_quote"] and value["quote"] not in matched),
            None,
        )
        if annotation is None:
            continue
        matched.add(annotation["quote"])
        run.requirement = SimpleNamespace(**row)
        drafts = generation_graph(run, provider=provider, passages=[text]).compile().invoke({"passage_ids": []})
        counts["drafts_proposed"] += len(drafts["candidates"])
        counts["drafts_validated"] += len(drafts["accepted"])
        counts["annotated_requirements_found"] += 1
        counts["annotated_requirements_with_drafts"] += bool(drafts["accepted"]) and annotation["draftable"]
        counts["requirements_with_matching_annotations"] += (
            annotation["kind"] == row["kind"]
            and annotation["ambiguous"] == bool(row["ambiguities"])
            and (not annotation.get("criterion") or annotation["criterion"] in row["acceptance_criteria"])
        )
