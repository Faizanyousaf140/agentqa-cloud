"""An offline baseline for explicit requirements and acceptance criteria."""

import re

from .generation_schemas import RequirementCandidate, RequirementsOutput, TestCandidate, TestsOutput

MODAL = re.compile(r"\b(?:must|shall|should|required to)\b", re.I)
ITEM_PREFIX = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?")
CRITERIA = re.compile(r"^acceptance criteri(?:a|on)\s*:\s*", re.I)
AMBIGUOUS = re.compile(r"\b(?:TBD|TBC|to be determined|as needed|where appropriate|reasonable time)\b", re.I)
QUALITY = re.compile(r"\b(?:latency|throughput|uptime|availability|WCAG|milliseconds|encrypt(?:ion|ed)?)\b", re.I)


class RuleBasedProvider:
    def analyze(self, text: str) -> RequirementsOutput:
        results: list[RequirementCandidate] = []
        non_functional_level: int | None = None
        current: RequirementCandidate | None = None
        source_start = 0
        collecting_criteria = False
        offset = 0
        for raw_line in text.splitlines(keepends=True):
            line_start = offset
            offset += len(raw_line)
            line = ITEM_PREFIX.sub("", raw_line).strip()
            if not line:
                continue
            if line.startswith("#"):
                level = len(line) - len(line.lstrip("#"))
                section = line.lstrip("# ").casefold()
                if section.startswith("non-functional") or section.startswith("nonfunctional"):
                    non_functional_level = level
                elif section.startswith("functional") or (
                    non_functional_level is not None and level <= non_functional_level
                ):
                    non_functional_level = None
                current = None
                collecting_criteria = False
                continue
            criterion = CRITERIA.match(line)
            if current is not None and criterion:
                value = line[criterion.end() :]
                if value:
                    current.acceptance_criteria.append(value)
                    current.source_quote = text[source_start:offset].rstrip()
                collecting_criteria = not value
                continue
            if current is not None and collecting_criteria and raw_line.lstrip().startswith(("- ", "* ", "+ ")):
                current.acceptance_criteria.append(line)
                current.source_quote = text[source_start:offset].rstrip()
                continue
            collecting_criteria = False
            current = None
            if MODAL.search(line) and len(line) <= 1200:
                source_start = line_start + raw_line.index(line)
                current = RequirementCandidate(
                    title=line[:200],
                    kind="non_functional" if non_functional_level is not None or QUALITY.search(line) else "functional",
                    source_quote=line,
                    acceptance_criteria=[],
                    ambiguities=[f"Clarify the wording: {match.group(0)}." for match in AMBIGUOUS.finditer(line)],
                )
                results.append(current)
        return RequirementsOutput(requirements=results)

    def generate(self, requirement: dict, passages: list[str]) -> TestsOutput:
        if requirement["ambiguities"] and not requirement["acceptance_criteria"]:
            return TestsOutput(test_cases=[])
        quotes = requirement["acceptance_criteria"] or [requirement["source_quote"]]
        return TestsOutput(
            test_cases=[
                TestCandidate(
                    title=f"Verify {quote.rstrip('.')}"[:200],
                    description="Check the documented behavior or acceptance criterion.",
                    preconditions="",
                    steps=["Reproduce the conditions described in the requirement.", "Observe the result."],
                    expected_result=quote,
                    test_type="positive",
                    priority="medium",
                    severity="major",
                    evidence_quote=quote,
                )
                for quote in quotes[:5]
            ]
        )
