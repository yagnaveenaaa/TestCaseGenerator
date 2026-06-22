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

#build the generation prompt
def build_generation_prompt(
    requirement_text: str,
    feature_name: Optional[str] = None,
    categories: Optional[List[str]] = None,
    rag_context: Optional[str] = None,
) -> str:
#set the categories             
    categories = categories or ["positive", "negative", "boundary", "security"]
    #set the feature
    feature = feature_name or "feature"
    #create a list of parts
    #add the feature, categories, test case schema, requirement text, and related context to the list of parts
    parts = [
        f"Feature: {feature}",
        f"Generate test cases for categories: {', '.join(categories)}.",
        TEST_CASE_SCHEMA,
        "--- REQUIREMENT ---",
        requirement_text.strip(),
    ]

    #if the rag context is provided, then add it to the list of parts
    if rag_context:
        #add the related context to the list of parts
        parts.extend(["--- RELATED CONTEXT (from knowledge base) ---", rag_context.strip()])

    #add the generate at least 2 test cases per category when applicable, ensure ids are unique and prefixed with the feature name to the list of parts
    parts.append(
        "Generate at least 2 test cases per category when applicable. "
        "Ensure IDs are unique and prefixed with the feature name."
    )

    return "\n\n".join(parts)

#build the analysis prompt
def build_analysis_prompt(requirement_text: str) -> str:
    #return the analysis prompt
    return f"""Analyze this requirement and return ONLY a JSON object with:
- feature: string (short name, e.g. login)
- actors: array of strings
- inputs: array of {{name, type, required, constraints}}
- business_rules: array of strings
- success_criteria: array of strings

Requirement:
{requirement_text.strip()}
"""


#format the test cases for display
def format_test_cases_for_display(test_cases: List[dict[str, Any]]) -> str:
    #create a list of lines
    #for each test case, add the category, id, and title to the list of lines
    lines = []
    for tc in test_cases:
        #add the test case to the list of lines
        lines.append(f"[{tc.get('category', '?')}] {tc.get('id', '?')}: {tc.get('title', '')}")
    #return the lines joined by a newline
    return "\n".join(lines)
