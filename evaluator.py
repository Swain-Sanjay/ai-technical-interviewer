from __future__ import annotations

from typing import Any

from question_gen import (
    LLMConfigurationError,
    _extract_text_from_response,
    _get_llm_client,
    is_llm_configured,
    try_parse_json,
)
from utils.prompts import build_evaluation_prompt, build_final_summary_prompt


def _normalize_score(raw_score: Any) -> float:
    try:
        score = float(raw_score)
    except (TypeError, ValueError):
        score = 0.0

    return max(0.0, min(10.0, round(score, 1)))


def _request_json_response(client: Any, model: str, system_message: str, prompt: str) -> dict[str, Any]:
    request_payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_message},
            {"role": "user", "content": prompt},
        ],
    }

    try:
        response = client.chat.completions.create(
            response_format={"type": "json_object"},
            **request_payload,
        )
    except Exception:
        response = client.chat.completions.create(**request_payload)

    return try_parse_json(_extract_text_from_response(response))


def _mock_evaluate_answer(question: str, answer: str) -> dict[str, Any]:
    word_count = len(answer.split())
    lower_answer = answer.lower()
    keywords = [
        "example",
        "complexity",
        "tradeoff",
        "optimization",
        "edge case",
        "time",
        "space",
    ]
    keyword_hits = sum(1 for keyword in keywords if keyword in lower_answer)

    base_score = 2.5
    if word_count >= 25:
        base_score += 2.0
    if word_count >= 60:
        base_score += 2.0
    if keyword_hits >= 2:
        base_score += 1.5
    if keyword_hits >= 4:
        base_score += 1.0

    score = _normalize_score(base_score)
    feedback = (
        f"This answer addresses the question with {word_count} words and shows "
        f"{'good' if keyword_hits >= 2 else 'basic'} technical depth."
    )
    improvement = (
        "Strengthen the answer by adding a concrete example, discussing edge cases, "
        "and explaining time/space tradeoffs more explicitly."
    )

    if word_count < 20:
        feedback = "The answer is too brief to fully demonstrate understanding."
    if "example" in lower_answer and word_count >= 40:
        improvement = "The structure is solid. Next, make the explanation more concise and emphasize optimization."

    return {
        "score": score,
        "feedback": feedback,
        "improvement": improvement,
    }


def _mock_summarize_interview(qa_results: list[dict[str, Any]]) -> dict[str, str]:
    average_score = sum(float(item["score"]) for item in qa_results) / max(len(qa_results), 1)

    if average_score >= 8:
        verdict = "Strong performance. You demonstrated solid understanding and interview-ready communication."
        strengths = "Clear explanations, good technical coverage, and evidence of structured thinking."
        weaknesses = "Add a bit more depth on tradeoffs and optimization to reach a stronger senior-level answer."
    elif average_score >= 6:
        verdict = "Promising performance. You have the fundamentals, with room to sharpen depth and precision."
        strengths = "You showed core topic knowledge and answered consistently across questions."
        weaknesses = "Push further into edge cases, implementation detail, and optimization discussion."
    else:
        verdict = "Foundational performance. More practice is needed before a live technical interview."
        strengths = "You attempted each question and started building technical reasoning."
        weaknesses = "Focus on clearer structure, more complete explanations, and stronger fundamentals."

    return {
        "strengths": strengths,
        "weaknesses": weaknesses,
        "final_verdict": verdict,
    }


def evaluate_answer(topic: str, difficulty: str, question: str, answer: str) -> dict[str, Any]:
    """Evaluate a candidate answer and return normalized JSON fields."""
    if not is_llm_configured():
        return _mock_evaluate_answer(question, answer)

    client, model = _get_llm_client()
    prompt = build_evaluation_prompt(topic, difficulty, question, answer)

    try:
        parsed = _request_json_response(
            client=client,
            model=model,
            system_message="You are a strict but fair technical interviewer.",
            prompt=prompt,
        )
    except LLMConfigurationError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Failed to evaluate answer: {exc}") from exc

    return {
        "score": _normalize_score(parsed.get("score")),
        "feedback": str(parsed.get("feedback", "Feedback was not returned.")).strip(),
        "improvement": str(
            parsed.get("improvement", "No improvement suggestions were returned.")
        ).strip(),
    }


def summarize_interview(
    topic: str,
    difficulty: str,
    qa_results: list[dict[str, Any]],
) -> dict[str, str]:
    """Generate a final performance summary for the completed interview."""
    if not is_llm_configured():
        return _mock_summarize_interview(qa_results)

    client, model = _get_llm_client()
    prompt = build_final_summary_prompt(topic, difficulty, qa_results)

    try:
        parsed = _request_json_response(
            client=client,
            model=model,
            system_message="Summarize interview performance clearly and encouragingly.",
            prompt=prompt,
        )
    except LLMConfigurationError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Failed to summarize interview: {exc}") from exc

    return {
        "strengths": str(parsed.get("strengths", "No strengths were returned.")).strip(),
        "weaknesses": str(parsed.get("weaknesses", "No weaknesses were returned.")).strip(),
        "final_verdict": str(parsed.get("final_verdict", "No final verdict was returned.")).strip(),
    }
