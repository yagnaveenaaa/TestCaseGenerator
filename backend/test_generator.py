"""Generate test cases via LLM or rule-based fallback."""

import json
import os
import re
from typing import Any, List, Optional

from dotenv import load_dotenv
from openai import OpenAI

from prompt_builder import (
    build_analysis_prompt,
    build_generation_prompt,
    SYSTEM_PROMPT,
)

load_dotenv()

FEATURE_PREFIX = {
    "positive": "POS",
    "negative": "NEG",
    "boundary": "BND",
    "security": "SEC",
}


def _parse_json_array(text: str) -> List[dict[str, Any]]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)
    if isinstance(data, dict) and "test_cases" in data:
        return data["test_cases"]
    if isinstance(data, list):
        return data
    raise ValueError("Expected JSON array of test cases")


def _infer_feature_name(requirement_text: str) -> str:
    lower = requirement_text.lower()
    keywords = ["login", "register", "signup", "payment", "search", "checkout", "profile"]
    for kw in keywords:
        if kw in lower:
            return kw.upper()
    words = re.findall(r"[a-zA-Z]+", requirement_text)
    return (words[0].upper() if words else "FEATURE")


def _fallback_test_cases(feature: str, requirement_text: str) -> List[dict[str, Any]]:
    """Rule-based fallback when no OpenAI API key is configured."""
    prefix = feature.replace(" ", "_").upper()
    cases: List[dict[str, Any]] = []

    cases.append({
        "id": f"{prefix}_POS_001",
        "category": "positive",
        "title": f"Valid {feature.lower()} with all required inputs",
        "preconditions": ["System is available", "Test data is prepared"],
        "steps": [
            "Navigate to the feature entry point",
            "Enter all valid required inputs",
            "Submit the request",
        ],
        "test_data": {"note": "Use valid values per requirement"},
        "expected_result": "Operation succeeds per success criteria in requirement",
        "priority": "high",
    })

    cases.append({
        "id": f"{prefix}_NEG_001",
        "category": "negative",
        "title": f"{feature} with missing required field",
        "preconditions": ["System is available"],
        "steps": [
            "Leave one required input empty",
            "Submit the request",
        ],
        "test_data": {"required_field": ""},
        "expected_result": "Validation error; operation rejected",
        "priority": "high",
    })

    cases.append({
        "id": f"{prefix}_NEG_002",
        "category": "negative",
        "title": f"{feature} with invalid input format",
        "preconditions": ["System is available"],
        "steps": [
            "Enter invalid format for a key input",
            "Submit the request",
        ],
        "test_data": {"input": "invalid@@@"},
        "expected_result": "Validation error with clear message",
        "priority": "medium",
    })

    cases.append({
        "id": f"{prefix}_BND_001",
        "category": "boundary",
        "title": f"{feature} at minimum allowed input length",
        "preconditions": ["Minimum length constraint is known"],
        "steps": [
            "Enter input at exact minimum length",
            "Submit the request",
        ],
        "test_data": {"input_length": "min"},
        "expected_result": "Accepted if valid; rejected if below minimum",
        "priority": "medium",
    })

    cases.append({
        "id": f"{prefix}_BND_002",
        "category": "boundary",
        "title": f"{feature} exceeding maximum allowed input length",
        "preconditions": ["Maximum length constraint is known"],
        "steps": [
            "Enter input one character above maximum",
            "Submit the request",
        ],
        "test_data": {"input_length": "max+1"},
        "expected_result": "Validation error; input rejected",
        "priority": "medium",
    })

    cases.append({
        "id": f"{prefix}_SEC_001",
        "category": "security",
        "title": f"Injection attempt in {feature.lower()} input",
        "preconditions": ["System is available"],
        "steps": [
            "Enter SQL/script injection payload in text field",
            "Submit the request",
        ],
        "test_data": {"input": "' OR 1=1 --"},
        "expected_result": "Request rejected; no data leakage or execution",
        "priority": "critical",
    })

    cases.append({
        "id": f"{prefix}_SEC_002",
        "category": "security",
        "title": f"Unauthorized access attempt for {feature.lower()}",
        "preconditions": ["User is not authenticated or lacks permission"],
        "steps": [
            "Attempt the operation without proper auth",
        ],
        "test_data": {},
        "expected_result": "401/403; no sensitive data exposed",
        "priority": "critical",
    })

    # Add traceability snippet from requirement
    snippet = requirement_text[:120].replace("\n", " ")
    for tc in cases:
        tc["traceability"] = {"requirement_snippet": snippet}

    return cases


class TestGenerator:
    def __init__(self, model: str = "gpt-4o-mini"):
        self.model = model
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=self.api_key) if self.api_key else None

    def analyze_requirement(self, requirement_text: str) -> dict[str, Any]:
        if not self.client:
            feature = _infer_feature_name(requirement_text)
            return {
                "feature": feature.lower(),
                "actors": ["user"],
                "inputs": [],
                "business_rules": [],
                "success_criteria": [requirement_text[:200]],
            }

        prompt = build_analysis_prompt(requirement_text)
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "Return only valid JSON."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        content = response.choices[0].message.content or "{}"
        content = re.sub(r"^```(?:json)?\s*", "", content.strip())
        content = re.sub(r"\s*```$", "", content)
        return json.loads(content)

    def generate(
        self,
        requirement_text: str,
        feature_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        rag_context: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        categories = categories or ["positive", "negative", "boundary", "security"]
        feature = feature_name or _infer_feature_name(requirement_text)

        if not self.client:
            return _fallback_test_cases(feature, requirement_text)

        prompt = build_generation_prompt(
            requirement_text=requirement_text,
            feature_name=feature,
            categories=categories,
            rag_context=rag_context,
        )

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
        )
        content = response.choices[0].message.content or "[]"
        test_cases = _parse_json_array(content)

        for i, tc in enumerate(test_cases):
            if not tc.get("id"):
                cat = tc.get("category", "positive")
                suffix = FEATURE_PREFIX.get(cat, "TC")
                tc["id"] = f"{feature.upper()}_{suffix}_{i + 1:03d}"

        return test_cases
