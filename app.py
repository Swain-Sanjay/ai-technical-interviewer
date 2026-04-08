from __future__ import annotations

from pathlib import Path
from statistics import mean

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from auth import create_auth_session, create_user, get_user_from_token, login_user, logout_user
from database.db import (
    cancel_interview,
    create_interview,
    finalize_interview,
    get_active_interview,
    get_interview_by_user,
    get_interview_responses,
    get_user_history,
    init_db,
    save_response,
    set_current_question,
)
from evaluator import evaluate_answer, summarize_interview
from question_gen import generate_question, is_llm_configured


BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
TOPICS = ["Python", "DSA", "Machine Learning", "System Design", "SQL", "JavaScript", "DBMS", "OOP"]
DIFFICULTIES = ["Easy", "Medium", "Hard"]
TOTAL_QUESTIONS = 10

init_db()

app = FastAPI(title="AI Technical Interviewer API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SignupRequest(BaseModel):
    username: str = Field(min_length=3)
    email: str
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    username_or_email: str
    password: str


class StartInterviewRequest(BaseModel):
    topic: str
    difficulty: str


class SubmitAnswerRequest(BaseModel):
    question_number: int
    question: str
    answer: str = Field(min_length=1)


def _build_auth_response(user: dict, token: str) -> dict:
    return {
        "token": token,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
        },
    }


def _extract_token(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header.",
        )
    return authorization.split(" ", 1)[1].strip()


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    token = _extract_token(authorization)
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        )
    user["session_token"] = token
    return user


@app.on_event("startup")
def startup_event() -> None:
    init_db()


@app.get("/api/config")
def get_config() -> dict:
    return {
        "topics": TOPICS,
        "difficulties": DIFFICULTIES,
        "total_questions": TOTAL_QUESTIONS,
        "demo_mode": not is_llm_configured(),
    }


@app.post("/api/auth/signup")
def signup(payload: SignupRequest) -> dict:
    success, message = create_user(payload.username, payload.email, payload.password)
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {
        "message": "Account created successfully. Please log in with your new credentials.",
        "email": payload.email,
    }


@app.post("/api/auth/login")
def login(payload: LoginRequest) -> dict:
    success, user_or_message = login_user(payload.username_or_email, payload.password)
    if not success:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(user_or_message))

    user = user_or_message
    token = create_auth_session(user["id"])
    return {"message": "Login successful.", **_build_auth_response(user, token)}


@app.get("/api/auth/me")
def me(user: dict = Depends(get_current_user)) -> dict:
    return {"user": {"id": user["id"], "username": user["username"], "email": user["email"]}}


@app.post("/api/auth/logout")
def logout(user: dict = Depends(get_current_user)) -> dict:
    logout_user(user["session_token"])
    return {"message": "Logged out successfully."}


@app.get("/api/interviews/active")
def active_interview(user: dict = Depends(get_current_user)) -> dict:
    interview = get_active_interview(user["id"])
    if not interview:
        return {"interview": None}

    return {
        "interview": {
            "id": interview["id"],
            "topic": interview["topic"],
            "difficulty": interview["difficulty"],
            "current_question_number": interview["current_question_number"],
            "question": interview["current_question"],
            "total_questions": interview["total_questions"],
        }
    }


@app.post("/api/interviews/start")
def start_interview(payload: StartInterviewRequest, user: dict = Depends(get_current_user)) -> dict:
    if payload.topic not in TOPICS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid topic selected.")
    if payload.difficulty not in DIFFICULTIES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid difficulty selected.")

    question = generate_question(payload.topic, payload.difficulty, [])
    interview_id = create_interview(user["id"], payload.topic, payload.difficulty, TOTAL_QUESTIONS)
    set_current_question(interview_id, 1, question)

    return {
        "message": "Interview started successfully.",
        "interview": {
            "id": interview_id,
            "topic": payload.topic,
            "difficulty": payload.difficulty,
            "current_question_number": 1,
            "question": question,
            "total_questions": TOTAL_QUESTIONS,
        },
    }


@app.post("/api/interviews/{interview_id}/answer")
def submit_answer(
    interview_id: int,
    payload: SubmitAnswerRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    interview = get_interview_by_user(interview_id, user["id"])
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found.")
    if interview["status"] != "in_progress":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This interview is already completed.")

    expected_question_number = int(interview["current_question_number"])
    current_question = str(interview["current_question"] or "").strip()
    if payload.question_number != expected_question_number:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Question number is out of sync.")
    if payload.question.strip() != current_question:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Question content is out of sync.")

    evaluation = evaluate_answer(interview["topic"], interview["difficulty"], current_question, payload.answer)
    save_response(
        interview_id=interview_id,
        question_number=payload.question_number,
        question=current_question,
        answer=payload.answer.strip(),
        score=evaluation["score"],
        feedback=evaluation["feedback"],
        improvement=evaluation["improvement"],
    )

    if payload.question_number >= int(interview["total_questions"]):
        responses = get_interview_responses(interview_id)
        qa_results = [
            {
                "question_number": item["question_number"],
                "question": item["question"],
                "answer": item["answer"],
                "score": item["score"],
                "feedback": item["feedback"],
                "improvement": item["improvement"],
            }
            for item in responses
        ]
        average_score = round(mean(item["score"] for item in qa_results), 2)
        summary = summarize_interview(interview["topic"], interview["difficulty"], qa_results)
        finalize_interview(
            interview_id=interview_id,
            average_score=average_score,
            strengths=summary["strengths"],
            weaknesses=summary["weaknesses"],
            final_verdict=summary["final_verdict"],
        )
        return {
            "message": "Interview completed successfully.",
            "evaluation": evaluation,
            "completed": True,
            "report": {
                "average_score": average_score,
                "strengths": summary["strengths"],
                "weaknesses": summary["weaknesses"],
                "final_verdict": summary["final_verdict"],
                "responses": responses,
            },
        }

    next_question_number = payload.question_number + 1
    used_questions = [item["question"] for item in get_interview_responses(interview_id)]
    next_question = generate_question(interview["topic"], interview["difficulty"], used_questions)
    set_current_question(interview_id, next_question_number, next_question)

    return {
        "message": "Answer evaluated successfully.",
        "evaluation": evaluation,
        "completed": False,
        "next_question": {"question_number": next_question_number, "question": next_question},
    }


@app.post("/api/interviews/{interview_id}/cancel")
def cancel_active_interview(interview_id: int, user: dict = Depends(get_current_user)) -> dict:
    interview = get_interview_by_user(interview_id, user["id"])
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found.")
    if interview["status"] != "in_progress":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only in-progress interviews can be cancelled.")

    cancel_interview(interview_id)
    return {"message": "Interview cancelled. You can choose a new subject now."}


@app.get("/api/interviews/{interview_id}")
def get_interview(interview_id: int, user: dict = Depends(get_current_user)) -> dict:
    interview = get_interview_by_user(interview_id, user["id"])
    if not interview:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found.")
    return {"interview": interview, "responses": get_interview_responses(interview_id)}


@app.get("/api/history")
def history(user: dict = Depends(get_current_user)) -> dict:
    return {"history": get_user_history(user["id"])}


if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/", include_in_schema=False)
    def serve_index() -> FileResponse:
        return FileResponse(FRONTEND_DIST / "index.html")


    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)

        target = FRONTEND_DIST / full_path
        if full_path and target.exists() and target.is_file():
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def frontend_missing() -> dict:
        return {
            "message": "Frontend build not found. Run `npm install` and `npm run build` inside `frontend/`, then restart the server."
        }
