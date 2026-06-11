"""Build LLM prompts for structured test case generation."""

from typing import Any, List, Optional

TEST_CASE_SCHEMA = """
Each test case must be a JSON object with these fields:
- id: string (e.g. LOGIN_POS_001)
- category: one of positive, negative, boundary, security
- title: short descriptive title
- preconditions: array of strings
- steps: array of strings (action steps)
- test_data: object with input field values
- expected_result: string
- priority: one of low, medium, high, critical
"""

SYSTEM_PROMPT = """You are an expert QA engineer. Generate comprehensive test cases from software requirements.
Cover positive (happy path), negative (invalid inputs and error paths), boundary (min/max/edge limits),
and security (injection, auth abuse, data leakage) scenarios.
Return ONLY a valid JSON array of test case objects. No markdown, no explanation."""


def build_generation_prompt(
    requirement_text: str,
    feature_name: Optional[str] = None,
    categories: Optional[List[str]] = None,
    rag_context: Optional[str] = None,
) -> str:
    categories = categories or ["positive", "negative", "boundary", "security"]
    feature = feature_name or "feature"

    parts = [
        f"Feature: {feature}",
        f"Generate test cases for categories: {', '.join(categories)}.",
        TEST_CASE_SCHEMA,
        "--- REQUIREMENT ---",
        requirement_text.strip(),
    ]

    if rag_context:
        parts.extend(["--- RELATED CONTEXT (from knowledge base) ---", rag_context.strip()])

    parts.append(
        "Generate at least 2 test cases per category when applicable. "
        "Ensure IDs are unique and prefixed with the feature name."
    )

    return "\n\n".join(parts)


def build_analysis_prompt(requirement_text: str) -> str:
    return f"""Analyze this requirement and return ONLY a JSON object with:
- feature: string (short name, e.g. login)
- actors: array of strings
- inputs: array of {{name, type, required, constraints}}
- business_rules: array of strings
- success_criteria: array of strings

Requirement:
{requirement_text.strip()}
"""


def format_test_cases_for_display(test_cases: List[dict[str, Any]]) -> str:
    lines = []
    for tc in test_cases:
        lines.append(f"[{tc.get('category', '?')}] {tc.get('id', '?')}: {tc.get('title', '')}")
    return "\n".join(lines)
