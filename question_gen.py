from __future__ import annotations

import json
import os
import random
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from utils.prompts import build_question_prompt


load_dotenv()


class LLMConfigurationError(RuntimeError):
    """Raised when the LLM client is not configured correctly."""


FOLLOW_UP_ANGLES = [
    "Compare the tradeoffs with an alternative approach.",
    "Mention common pitfalls and how to avoid them.",
    "Explain how you would optimize this for production scale.",
    "Discuss the time and space complexity in your answer.",
    "Include one real-world use case to ground the explanation.",
]


MOCK_QUESTIONS = {
    "Python": {
        "Easy": [
            "What is the difference between a list and a tuple in Python, and when would you use each?",
            "Explain how Python dictionaries store key-value pairs and why lookup is usually fast.",
            "What is the purpose of list comprehension in Python, and when is it better than a regular loop?",
            "What is the difference between `is` and `==` in Python?",
        ],
        "Medium": [
            "How does Python's garbage collection work, and what role does reference counting play?",
            "Describe how decorators work in Python and provide a practical use case.",
            "How would you use generators in Python to process large datasets efficiently?",
            "Explain the difference between shallow copy and deep copy in Python.",
        ],
        "Hard": [
            "Explain the Global Interpreter Lock in Python and discuss when it becomes a bottleneck.",
            "How would you design an efficient, memory-conscious data processing pipeline in Python for large files?",
            "How would you structure a Python service for concurrency-heavy workloads involving I/O and CPU work?",
            "Explain how metaclasses work in Python and when they are justified.",
        ],
    },
    "DSA": {
        "Easy": [
            "What is the difference between an array and a linked list?",
            "Explain binary search and the conditions required for it to work correctly.",
            "What are stack and queue data structures, and when would you use each?",
            "How do hash tables achieve fast average lookup time?",
        ],
        "Medium": [
            "How would you detect a cycle in a linked list, and why does your approach work?",
            "Compare BFS and DFS and describe a scenario where each one is preferred.",
            "How would you find the first non-repeating character in a string efficiently?",
            "Explain how heap data structures are used to solve top-K style problems.",
        ],
        "Hard": [
            "Design an algorithm to find the shortest path in a weighted graph and explain the tradeoffs.",
            "How would you solve the top K frequent elements problem efficiently for large inputs?",
            "Explain how segment trees work and when they are preferable to prefix sums.",
            "How would you design an LRU cache and what data structures would you combine?",
        ],
    },
    "Machine Learning": {
        "Easy": [
            "What is the difference between supervised and unsupervised learning?",
            "Explain overfitting in machine learning and how you can reduce it.",
            "What is the difference between training, validation, and test datasets?",
            "What does feature scaling do, and why can it matter for some models?",
        ],
        "Medium": [
            "How do precision, recall, and F1-score differ, and when is each metric especially important?",
            "What is the bias-variance tradeoff, and how does it affect model selection?",
            "How would you handle class imbalance in a machine learning dataset?",
            "Explain the difference between bagging and boosting.",
        ],
        "Hard": [
            "How would you diagnose and improve a production model whose performance has degraded over time?",
            "Explain how gradient boosting works and why it often performs well on structured data.",
            "How would you design an end-to-end MLOps pipeline for retraining, validation, and deployment?",
            "What are the key tradeoffs between model interpretability and predictive performance?",
        ],
    },
    "System Design": {
        "Easy": [
            "What is horizontal scaling, and how is it different from vertical scaling?",
            "Why are caches used in backend systems, and what problems do they introduce?",
            "What is a load balancer and why is it important?",
            "What is the difference between SQL and NoSQL at a high level in system design?",
        ],
        "Medium": [
            "How would you design a URL shortener service?",
            "How would you design a notification system that supports email and push delivery?",
            "Explain how rate limiting works and where you would enforce it.",
            "How would you design a file upload service for large media files?",
        ],
        "Hard": [
            "How would you design a highly available chat application that supports millions of users?",
            "Design a distributed job queue and explain how you would handle retries and dead-letter jobs.",
            "How would you design a scalable recommendation service with low-latency reads?",
            "Design a real-time analytics pipeline and explain the ingestion, processing, and storage tradeoffs.",
        ],
    },
    "SQL": {
        "Easy": [
            "What is the difference between `WHERE` and `HAVING` in SQL?",
            "What are primary keys and foreign keys?",
            "Explain the difference between `INNER JOIN` and `LEFT JOIN`.",
            "What does `GROUP BY` do in SQL?",
        ],
        "Medium": [
            "How would you find the second highest salary in a table?",
            "What are indexes in SQL, and what tradeoffs do they introduce?",
            "How would you write a query to identify duplicate rows based on one or more columns?",
            "Explain window functions and give a practical example.",
        ],
        "Hard": [
            "How would you optimize a slow SQL query used in a high-traffic production endpoint?",
            "Explain transaction isolation levels and what anomalies they prevent.",
            "How would you design partitioning or sharding strategy for a very large relational dataset?",
            "How would you debug lock contention and deadlocks in a busy SQL system?",
        ],
    },
    "JavaScript": {
        "Easy": [
            "What is the difference between `let`, `const`, and `var` in JavaScript?",
            "What is the difference between `==` and `===`?",
            "Explain what a promise is in JavaScript.",
            "What are arrow functions and how do they differ from regular functions?",
        ],
        "Medium": [
            "Explain the event loop in JavaScript and how asynchronous tasks are scheduled.",
            "What are closures in JavaScript, and where are they useful?",
            "How does prototypal inheritance work in JavaScript?",
            "How would you debounce a function and when would you use it?",
        ],
        "Hard": [
            "How would you diagnose and fix memory leaks in a large JavaScript application?",
            "Explain the rendering pipeline in modern browsers and how JavaScript can affect performance.",
            "How would you architect state management for a complex frontend application?",
            "What are the tradeoffs between server-side rendering, static generation, and client-side rendering?",
        ],
    },
    "DBMS": {
        "Easy": [
            "What is normalization, and why is it used in databases?",
            "What is the difference between a primary key and a unique key?",
            "What is a transaction in DBMS?",
            "What is the difference between row-level and table-level locking?",
        ],
        "Medium": [
            "Explain ACID properties and why they matter.",
            "What is the difference between clustered and non-clustered indexes?",
            "How do deadlocks happen in databases and how can they be resolved?",
            "How would you choose between normalization and denormalization?",
        ],
        "Hard": [
            "How would you design replication and failover for a critical relational database?",
            "Explain MVCC and how it improves concurrency in databases.",
            "How would you investigate a sudden increase in query latency in a production DBMS?",
            "What factors guide your choice between relational and distributed database architectures?",
        ],
    },
    "OOP": {
        "Easy": [
            "What are the four main principles of object-oriented programming?",
            "What is the difference between encapsulation and abstraction?",
            "What is inheritance, and when can overusing it become a problem?",
            "What is polymorphism in object-oriented programming?",
        ],
        "Medium": [
            "What is composition over inheritance, and why is it often recommended?",
            "Explain the SOLID principles with one example.",
            "How would you design a class hierarchy for a payment processing system?",
            "When would you use an interface instead of an abstract base class?",
        ],
        "Hard": [
            "How would you refactor a tightly coupled OOP codebase toward better maintainability?",
            "Explain common design patterns you would use in a scalable enterprise application.",
            "How do you balance extensibility with simplicity in object-oriented architecture?",
            "What are the tradeoffs between domain-rich models and an anemic domain model?",
        ],
    },
}


def validate_llm_configuration() -> None:
    """Raise a helpful error when required environment variables are missing."""
    _get_llm_client()


def is_llm_configured() -> bool:
    """Return True when the required LLM environment variables are available."""
    api_key = os.getenv("LLM_API_KEY", "").strip()
    model = os.getenv("LLM_MODEL", "").strip()
    return bool(api_key and model and api_key != "your_api_key_here")


def _get_llm_client() -> tuple[OpenAI, str]:
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL")

    if not api_key or not model or api_key.strip() == "your_api_key_here":
        raise LLMConfigurationError(
            "Missing LLM configuration. Please set LLM_API_KEY and LLM_MODEL in your environment."
        )

    client = OpenAI(api_key=api_key, base_url=base_url)
    return client, model


def _extract_text_from_response(response: Any) -> str:
    output_text = getattr(response, "output_text", None)
    if output_text:
        return output_text.strip()

    choices = getattr(response, "choices", None)
    if choices:
        message = getattr(choices[0], "message", None)
        if message and getattr(message, "content", None):
            content = message.content
            if isinstance(content, str):
                return content.strip()
            if isinstance(content, list):
                joined = "".join(
                    item.get("text", "") if isinstance(item, dict) else getattr(item, "text", "")
                    for item in content
                )
                return joined.strip()

    raise ValueError("Unable to extract text from the LLM response.")


def _generate_mock_question(
    topic: str,
    difficulty: str,
    exclude_questions: list[str] | None = None,
) -> str:
    excluded = {item.strip() for item in (exclude_questions or [])}
    topic_bank = MOCK_QUESTIONS.get(topic, MOCK_QUESTIONS["Python"])
    question_bank = topic_bank.get(difficulty, topic_bank["Easy"])
    available_questions = [question for question in question_bank if question not in excluded]
    if available_questions:
        return random.choice(available_questions)

    seed_question = random.choice(question_bank)
    angle = random.choice(FOLLOW_UP_ANGLES)
    return f"{seed_question} {angle}"


def generate_question(
    topic: str,
    difficulty: str,
    exclude_questions: list[str] | None = None,
) -> str:
    """Generate a single interview question using an OpenAI-compatible model."""
    if not is_llm_configured():
        return _generate_mock_question(topic, difficulty, exclude_questions)

    client, model = _get_llm_client()
    prompt = build_question_prompt(topic, difficulty)

    try:
        response = client.chat.completions.create(
            model=model,
            temperature=0.8,
            messages=[
                {
                    "role": "system",
                    "content": "You generate concise technical interview questions.",
                },
                {"role": "user", "content": prompt},
            ],
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to generate question: {exc}") from exc

    question = _extract_text_from_response(response).strip()
    return question.strip('"')


def try_parse_json(content: str) -> dict[str, Any]:
    """Attempt to parse JSON, trimming code fences when necessary."""
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1:
        cleaned = cleaned[start : end + 1]

    return json.loads(cleaned)
