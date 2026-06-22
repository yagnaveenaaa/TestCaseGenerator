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
#analyze the requirement
    def analyze_requirement(self, requirement_text: str) -> dict[str, Any]:
        #if the client is not configured, then use the fallback test cases
        if not self.client:
            #infer the feature name
            feature = _infer_feature_name(requirement_text)
            return {
                "feature": feature.lower(),
                "actors": ["user"],
                "inputs": [],
                "business_rules": [],
                "success_criteria": [requirement_text[:200]],
            }
        #build the analysis prompt              
        prompt = build_analysis_prompt(requirement_text)
        #create the response using the client
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "Return only valid JSON."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
        )
        #get the content from the response
        #remove the json tags from the content
        content = response.choices[0].message.content or "{}"
        #remove the json tags from the content
        content = re.sub(r"^```(?:json)?\s*", "", content.strip())
        #remove the json tags from the content
        content = re.sub(r"\s*```$", "", content)
        #load the content as a json object
        return json.loads(content)

    #generate the test cases
    #generate the test cases
    def generate(
        self,
        requirement_text: str,
        feature_name: Optional[str] = None,
        categories: Optional[List[str]] = None,
        rag_context: Optional[str] = None,
    ) -> List[dict[str, Any]]:
        #set the categories
        categories = categories or ["positive", "negative", "boundary", "security"]
        feature = feature_name or _infer_feature_name(requirement_text)
        #if the client is not configured, then use the fallback test cases
        if not self.client:
            return _fallback_test_cases(feature, requirement_text)
        #build the generation prompt
        prompt = build_generation_prompt(
            requirement_text=requirement_text,
            feature_name=feature,
            categories=categories,
            rag_context=rag_context,
        )
        #create the response using the client
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
        )
        #get the content from the response
        #remove the json tags from the content
        content = response.choices[0].message.content or "[]"
        #remove the json tags from the content
        content = re.sub(r"^```(?:json)?\s*", "", content.strip())
        #remove the json tags from the content
        content = re.sub(r"\s*```$", "", content)
        #load the content as a json object
        #parse the content as a json array
        test_cases = _parse_json_array(content)
        #for each test case, set the id                                 
        for i, tc in enumerate(test_cases):
            #if the id is not set, then set the id
            if not tc.get("id"):
                #get the category
                cat = tc.get("category", "positive")
                suffix = FEATURE_PREFIX.get(cat, "TC")
                tc["id"] = f"{feature.upper()}_{suffix}_{i + 1:03d}"
        #return the test cases          
        return test_cases
#export the test cases to an excel file
def export_test_cases_to_excel(test_cases: List[dict[str, Any]], excel_path: Path):
    #create a new workbook
    workbook = Workbook()
    #get the active sheet
    sheet = workbook.active
    #set the columns
    sheet.columns = [get_column_letter(i) for i in range(1, len(test_cases[0]) + 1)]
    for i, tc in enumerate(test_cases):
        #set the id
        sheet.cell(row=i + 1, column=1, value=tc.get("id"))
        #set the category
        sheet.cell(row=i + 1, column=2, value=tc.get("category"))
        #set the title
        sheet.cell(row=i + 1, column=3, value=tc.get("title"))
    #save the workbook
    workbook.save(excel_path)
    #return the excel path
    return excel_path