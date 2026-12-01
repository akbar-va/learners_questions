"""Simple Learner's Driving Test Quiz Flask Application."""

import os
import random
import secrets
from flask import Flask, redirect, render_template, request, session, url_for

from questions import CATEGORIES, QUESTIONS

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(16)

PASS_PERCENTAGE = 80
QUESTION_MAP = {q["id"]: q for q in QUESTIONS}


def _get_filtered_questions(category: str):
    if category == "All" or category not in CATEGORIES:
        return list(QUESTIONS)
    return [q for q in QUESTIONS if q["category"] == category]


@app.route("/")
def index():
    """Render the quiz home/setup page."""
    category_counts = {
        cat: len(_get_filtered_questions(cat)) for cat in CATEGORIES
    }
    return render_template(
        "index.html",
        categories=CATEGORIES,
        category_counts=category_counts,
        pass_percentage=PASS_PERCENTAGE,
    )


@app.route("/start", methods=["POST"])
def start_quiz():
    """Initialize a new quiz session."""
    category = request.form.get("category", "All")
    try:
        count = int(request.form.get("count", 10))
    except ValueError:
        count = 10

    pool = _get_filtered_questions(category)
    random.shuffle(pool)
    selected = pool[: max(1, min(count, len(pool)))]

    session["quiz"] = {
        "category": category,
        "question_ids": [q["id"] for q in selected],
        "current_index": 0,
        "answers": {},  # str(question_id) -> selected_index
        "last_feedback": None,
    }
    return redirect(url_for("quiz"))


@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    """Display the current question or process an answer submission."""
    quiz_state = session.get("quiz")
    if not quiz_state or not quiz_state.get("question_ids"):
        return redirect(url_for("index"))

    question_ids = quiz_state["question_ids"]
    idx = quiz_state["current_index"]

    if idx >= len(question_ids):
        return redirect(url_for("result"))

    current_q = QUESTION_MAP[question_ids[idx]]
    error = None

    if request.method == "POST":
        action = request.form.get("action", "submit")

        if action == "next":
            quiz_state["current_index"] = idx + 1
            quiz_state["last_feedback"] = None
            session["quiz"] = quiz_state
            if quiz_state["current_index"] >= len(question_ids):
                return redirect(url_for("result"))
            return redirect(url_for("quiz"))

        selected_raw = request.form.get("option")
        if selected_raw is None:
            error = "Please select an answer before submitting."
        else:
            try:
                selected_index = int(selected_raw)
            except ValueError:
                selected_index = -1

            if not (0 <= selected_index < len(current_q["options"])):
                error = "Invalid option selected."
            else:
                is_correct = selected_index == current_q["correct_index"]
                quiz_state["answers"][str(current_q["id"])] = selected_index
                quiz_state["last_feedback"] = {
                    "selected_index": selected_index,
                    "is_correct": is_correct,
                }
                session["quiz"] = quiz_state

    feedback = quiz_state.get("last_feedback")
    total = len(question_ids)
    progress_percent = int(((idx + (1 if feedback else 0)) / total) * 100)

    return render_template(
        "quiz.html",
        question=current_q,
        question_number=idx + 1,
        total_questions=total,
        progress_percent=progress_percent,
        feedback=feedback,
        error=error,
        is_last=(idx + 1 == total),
    )


@app.route("/result")
def result():
    """Display the final quiz score and question-by-question review."""
    quiz_state = session.get("quiz")
    if not quiz_state or not quiz_state.get("question_ids"):
        return redirect(url_for("index"))

    answers = quiz_state.get("answers", {})
    review = []
    score = 0

    for q_id in quiz_state["question_ids"]:
        q = QUESTION_MAP[q_id]
        user_idx = answers.get(str(q_id))
        is_correct = user_idx == q["correct_index"]
        if is_correct:
            score += 1
        review.append(
            {
                "question": q["question"],
                "category": q["category"],
                "options": q["options"],
                "user_index": user_idx,
                "correct_index": q["correct_index"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )

    total = len(quiz_state["question_ids"])
    percentage = round((score / total) * 100) if total else 0
    passed = percentage >= PASS_PERCENTAGE

    return render_template(
        "result.html",
        score=score,
        total=total,
        percentage=percentage,
        passed=passed,
        pass_percentage=PASS_PERCENTAGE,
        category=quiz_state.get("category", "All"),
        review=review,
    )


@app.route("/reset")
def reset():
    """Clear quiz session and return to home page."""
    session.pop("quiz", None)
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
