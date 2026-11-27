"""LangGraph stages for collecting, proposing and validating structured QA artifacts."""

import hashlib
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from apps.requirements.models import WorkflowRun
from apps.testcases.serializers import TestCaseSerializer

from . import generation_provider, retrieval
from .models import DocumentChunk

MAX_REQUIREMENTS = 32
MAX_TEST_CASES = 5


class WorkflowState(TypedDict, total=False):
    passage_ids: list[int]
    candidates: list[dict]
    accepted: list[dict]
    discarded: int


def analysis_graph(run: WorkflowRun, *, provider: generation_provider.GenerationProvider | None = None) -> StateGraph:
    text = run.document.extracted_text

    def extract(state: WorkflowState) -> WorkflowState:
        adapter = provider if provider is not None else generation_provider.build_provider(run.provider, run.model)
        output = adapter.analyze(text)
        return {"candidates": [item.model_dump() for item in output.requirements]}

    def validate(state: WorkflowState) -> WorkflowState:
        seen = set()
        accepted = []
        for item in state["candidates"]:
            quote = item["source_quote"].strip()
            title = item["title"].strip()
            if not quote or not title or len(quote) > 1600 or len(title) > 200:
                continue
            start = text.find(quote)
            span = (start, start + len(quote))
            if start < 0 or span in seen:
                continue
            seen.add(span)
            criteria = list(dict.fromkeys(value.strip() for value in item["acceptance_criteria"]))
            ambiguities = list(dict.fromkeys(value.strip() for value in item["ambiguities"]))
            accepted.append(
                {
                    "title": title,
                    "kind": item["kind"],
                    "source_quote": quote,
                    "char_start": start,
                    "char_end": span[1],
                    "acceptance_criteria": [value for value in criteria if value and value in quote][:12],
                    "ambiguities": [value[:400] for value in ambiguities if value][:10],
                }
            )
            if len(accepted) == MAX_REQUIREMENTS:
                break
        return {"accepted": accepted, "discarded": len(state["candidates"]) - len(accepted)}

    graph = StateGraph(WorkflowState)
    graph.add_node("extract", extract)
    graph.add_node("validate", validate)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "validate")
    graph.add_edge("validate", END)
    return graph


def generation_graph(
    run: WorkflowRun,
    *,
    provider: generation_provider.GenerationProvider | None = None,
    passages: list[str] | None = None,
) -> StateGraph:
    requirement = run.requirement
    project = run.document.project

    def find_passages(state: WorkflowState) -> WorkflowState:
        hits = retrieval.search(project, f"{requirement.title}\n{requirement.source_quote}", k=4)
        return {"passage_ids": [hit.chunk.pk for hit in hits]}

    def propose(state: WorkflowState) -> WorkflowState:
        context = passages
        if context is None:
            passage_ids = state.get("passage_ids", [])
            excerpts = (
                DocumentChunk.objects.filter(project=project, pk__in=passage_ids).in_bulk() if passage_ids else {}
            )
            context = [excerpts[pk].content[:1600] for pk in passage_ids if pk in excerpts]
        adapter = provider if provider is not None else generation_provider.build_provider(run.provider, run.model)
        output = adapter.generate(
            {
                "title": requirement.title,
                "kind": requirement.kind,
                "source_quote": requirement.source_quote,
                "acceptance_criteria": requirement.acceptance_criteria,
                "ambiguities": requirement.ambiguities,
            },
            context,
        )
        return {"candidates": [item.model_dump() for item in output.test_cases]}

    def validate(state: WorkflowState) -> WorkflowState:
        accepted = []
        seen = set()
        for item in state["candidates"]:
            evidence = item["evidence_quote"].strip()
            if not evidence or evidence not in requirement.source_quote:
                continue
            serializer = TestCaseSerializer(data=item)
            if not serializer.is_valid():
                continue
            fields = dict(serializer.validated_data)
            if any(len(fields[key]) > 4000 for key in ("description", "preconditions", "expected_result")):
                continue
            signature = " ".join(fields["title"].casefold().split())
            if signature in seen:
                continue
            seen.add(signature)
            start = requirement.source_quote.index(evidence)
            accepted.append(
                {
                    **fields,
                    "draft_key": hashlib.sha256(signature.encode()).hexdigest(),
                    "evidence_start": start,
                    "evidence_end": start + len(evidence),
                }
            )
            if len(accepted) == MAX_TEST_CASES:
                break
        return {"accepted": accepted, "discarded": len(state["candidates"]) - len(accepted)}

    graph = StateGraph(WorkflowState)
    graph.add_node("retrieve", find_passages)
    graph.add_node("propose", propose)
    graph.add_node("validate", validate)
    graph.add_edge(START, "propose" if run.provider == "rules" or passages is not None else "retrieve")
    graph.add_edge("retrieve", "propose")
    graph.add_edge("propose", "validate")
    graph.add_edge("validate", END)
    return graph
