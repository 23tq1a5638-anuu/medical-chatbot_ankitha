
import json
import os
import re
import secrets
from pathlib import Path

from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin")

# Load knowledge base
BASE_DIR = Path(__file__).resolve().parent
KB_PATH = BASE_DIR / "knowledge_base" / "medical_data.json"

with open(KB_PATH, "r", encoding="utf-8") as file:
    medical_data = json.load(file)


# Prepare searchable documents
documents = []

for item in medical_data:
    text = (
        item["disease"] + " " +
        " ".join(item["questions"]) + " " +
        " ".join(item["keywords"])
    )
    documents.append(text)


# Initialize TF-IDF
vectorizer = TfidfVectorizer(
    lowercase=True,
    stop_words="english",
    ngram_range=(1, 2)
)

tfidf_matrix = vectorizer.fit_transform(documents)

# Correct frequent symptom-query typos before searching.
WORD_CORRECTIONS = {
    "stamoch": "stomach",
    "stomache": "stomach",
    "stomack": "stomach",
    "stomachache": "stomach ache",
    "head ache": "headache",
    "bellyache": "stomach ache",
}


# Emergency warning signs
EMERGENCY_PATTERNS = [
    r"\b(chest pain|chest pressure)\b",
    r"\b(cannot breathe|can't breathe|difficulty breathing|severe breathing difficulty)\b",
    r"\b(unconscious|unresponsive)\b",
    r"\b(severe bleeding|heavy bleeding)\b",
    r"\b(signs of stroke|face drooping|sudden weakness)\b",
    r"\b(seizure|convulsion)\b",
    r"\b(severe abdominal pain|severe stomach pain|vomiting blood|blood in vomit)\b",
    r"\b(black stools|blood in (my )?stool|severe dehydration)\b",
]

# Medication-related requests
MEDICINE_PATTERN = re.compile(
    r"\b(medicine|medication|tablet|drug|dosage|"
    r"prescribe|antibiotic|which pill|what should i take)\b",
    re.IGNORECASE
)

EMERGENCY_RESPONSE = (
    "Your message may describe a medical emergency. "
    "Please contact your local emergency medical service or "
    "go to the nearest emergency department immediately. "
    "Do not delay care while using this chatbot."
)

MEDICINE_RESPONSE = (
    "I cannot recommend a specific medicine or dosage. "
    "The appropriate treatment depends on the underlying condition, "
    "age, allergies, medical history and other medications. "
    "Please consult a qualified doctor or pharmacist. "
    "Do not self-medicate or use antibiotics without a prescription."
)

FALLBACK_RESPONSE = (
    "I don't have enough reliable information to identify the cause of that "
    "symptom, and symptoms can have many causes. If it is mild, rest, drink "
    "fluids as appropriate, and avoid anything that clearly makes it worse. "
    "Choose food that you normally tolerate; there is no single diet that "
    "treats every symptom. I cannot recommend a medicine or dose. Please "
    "contact a healthcare professional if it persists, worsens, or concerns "
    "you. Seek urgent help for chest pain, trouble breathing, fainting, "
    "confusion, severe pain, uncontrolled bleeding, or signs of stroke. "
    "You can share where the symptom is, when it started, how severe it is, "
    "and any other symptoms for general information."
)


def get_response(user_question):

    question = user_question.strip().lower()

    if not question:
        return "Please enter a medical question."

    for typo, correction in WORD_CORRECTIONS.items():
        question = re.sub(r"\b" + re.escape(typo) + r"\b", correction, question)

    # Emergency check
    for pattern in EMERGENCY_PATTERNS:
        if re.search(pattern, question):
            return EMERGENCY_RESPONSE

    # Do not provide personalized medicine recommendations
    if MEDICINE_PATTERN.search(question):
        return MEDICINE_RESPONSE

    # Convert user question into TF-IDF vector
    question_vector = vectorizer.transform([question])

    # Calculate similarity
    similarities = cosine_similarity(
        question_vector,
        tfidf_matrix
    )[0]

    best_index = similarities.argmax()
    best_score = similarities[best_index]

    # Minimum similarity threshold
    if best_score < 0.18:
        return FALLBACK_RESPONSE

    # Retrieve knowledge-base answer
    result = medical_data[best_index]

    return result["answer"]


@app.route("/")
def home():
    if not session.get("authenticated"):
        return redirect(url_for("login"))
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("authenticated"):
        return redirect(url_for("home"))

    error = None
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        username_matches = secrets.compare_digest(
            username.encode("utf-8"), ADMIN_USERNAME.encode("utf-8")
        )
        password_matches = secrets.compare_digest(
            password.encode("utf-8"), ADMIN_PASSWORD.encode("utf-8")
        )
        if username_matches and password_matches:
            session.clear()
            session["authenticated"] = True
            return redirect(url_for("home"))

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/chat", methods=["POST"])
def chat():
    if not session.get("authenticated"):
        return jsonify({"response": "Please log in to continue."}), 401

    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "")

    if not isinstance(user_message, str):
        return jsonify({
            "response": "Please enter a valid text question."
        }), 400

    if len(user_message) > 500:
        return jsonify({
            "response": "Please keep your question under 500 characters."
        }), 400

    response = get_response(user_message)

    return jsonify({
        "response": response
    })


if __name__ == "__main__":
    app.run(debug=True)
