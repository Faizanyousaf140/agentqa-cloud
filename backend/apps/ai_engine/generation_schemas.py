from typing import Literal

from pydantic import BaseModel, ConfigDict


class StructuredOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RequirementCandidate(StructuredOutput):
    title: str
    kind: Literal["functional", "non_functional"]
    source_quote: str
    acceptance_criteria: list[str]
    ambiguities: list[str]


class RequirementsOutput(StructuredOutput):
    requirements: list[RequirementCandidate]


class TestCandidate(StructuredOutput):
    title: str
    description: str
    preconditions: str
    steps: list[str]
    expected_result: str
    test_type: Literal["positive", "negative", "boundary", "edge"]
    priority: Literal["low", "medium", "high", "critical"]
    severity: Literal["trivial", "minor", "major", "critical"]
    evidence_quote: str


class TestsOutput(StructuredOutput):
    test_cases: list[TestCandidate]


class FailureOutput(StructuredOutput):
    category: Literal["application_bug", "test_issue", "environment", "inconclusive"]
    evidence: str
    hypothesis: str
    next_step: str
