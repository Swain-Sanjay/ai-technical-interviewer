from __future__ import annotations

import json
from typing import Any


def build_question_prompt(topic: str, difficulty: str) -> str:
    """Prompt template for question generation."""
    return (
        f"You are a technical interviewer. Generate one {difficulty} level question on "
        f"{topic}. Do not include answer. Return only the question text."
    )


def build_evaluation_prompt(topic: str, difficulty: str, question: str, answer: str) -> str:
    """Prompt template for answer evaluation with strict JSON output."""
    return (
        "Evaluate candidate answer based on correctness, clarity, and optimization. "
        "Return score (0-10), feedback, and improvement.\n\n"
        f"Topic: {topic}\n"
        f"Difficulty: {difficulty}\n"
        f"Question: {question}\n"
        f"Candidate Answer: {answer}\n\n"
        "Return valid JSON in this exact shape:\n"
        '{"score": 0, "feedback": "text", "improvement": "text"}'
    )


def build_final_summary_prompt(
    topic: str,
    difficulty: str,
    qa_results: list[dict[str, Any]],
) -> str:
    """Prompt template for final interview summary with strict JSON output."""
    serialized_results = json.dumps(qa_results, ensure_ascii=True, indent=2)
    return (
        "Summarize candidate performance with strengths, weaknesses, and final verdict.\n\n"
        f"Topic: {topic}\n"
        f"Difficulty: {difficulty}\n"
        "Interview Results:\n"
        f"{serialized_results}\n\n"
        "Return valid JSON in this exact shape:\n"
        '{"strengths": "text", "weaknesses": "text", "final_verdict": "text"}'
    )
