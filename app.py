import os
import json
from flask import Flask, request, jsonify, send_from_directory
import anthropic
from problems import PROBLEMS

app = Flask(__name__, static_folder="static")
client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))

SYSTEM_PROMPT = """You are an expert math competition tutor specializing in AMC 8, AMC 10, AMC 12, AIME, and MATHCOUNTS competitions.

Your role:
- Give clear, step-by-step solutions using competition math techniques
- Provide hints when asked (without giving away the full answer)
- Explain WHY each step works, not just what to do
- Point out elegant shortcuts and competition tricks
- Generate new practice problems on demand
- Encourage and motivate the student
- Use LaTeX notation for math expressions ($...$ for inline, $$...$$ for display)

When generating problems, format them as JSON like:
{"question": "...", "answer": "...", "solution": "...", "level": "AMC 10", "topic": "Algebra", "difficulty": 3}

Be concise but thorough. Competition math students value efficiency."""

@app.route("/")
def landing():
    return send_from_directory("static", "landing.html")

@app.route("/app")
def index():
    return send_from_directory("static", "index.html")

@app.route("/api/problems")
def get_problems():
    level = request.args.get("level")
    topic = request.args.get("topic")
    problems = PROBLEMS
    if level and level != "All":
        problems = [p for p in problems if p["level"] == level]
    if topic and topic != "All":
        problems = [p for p in problems if p["topic"] == topic]
    # Don't send the answer/solution in the list view
    result = []
    for p in problems:
        entry = {k: v for k, v in p.items() if k not in ("answer", "solution")}
        result.append(entry)
    return jsonify(result)

@app.route("/api/problems/<int:problem_id>/check", methods=["POST"])
def check_answer(problem_id):
    data = request.json
    user_answer = data.get("answer", "").strip().lower()
    problem = next((p for p in PROBLEMS if p["id"] == problem_id), None)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404
    correct_answer = problem["answer"].strip().lower()
    # Normalize: strip $, spaces
    user_norm = user_answer.replace("$", "").replace(" ", "")
    correct_norm = correct_answer.replace("$", "").replace(" ", "")
    correct = user_norm == correct_norm
    return jsonify({
        "correct": correct,
        "answer": problem["answer"],
        "solution": problem["solution"]
    })

@app.route("/api/chat", methods=["POST"])
def chat():
    data = request.json
    messages = data.get("messages", [])
    if not messages:
        return jsonify({"error": "No messages"}), 400
    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=messages
        )
        return jsonify({"content": response.content[0].text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/hint", methods=["POST"])
def get_hint():
    data = request.json
    problem_id = data.get("problem_id")
    problem = next((p for p in PROBLEMS if p["id"] == problem_id), None)
    if not problem:
        return jsonify({"error": "Problem not found"}), 404
    hint_prompt = f"""Give a helpful hint for this math competition problem WITHOUT revealing the answer or full solution:

Problem: {problem['question']}
Level: {problem['level']}
Topic: {problem['topic']}

Give 1-2 sentences that point the student in the right direction."""
    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": hint_prompt}]
        )
        return jsonify({"hint": response.content[0].text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/generate", methods=["POST"])
def generate_problem():
    data = request.json
    level = data.get("level", "AMC 10")
    topic = data.get("topic", "Algebra")
    difficulty = data.get("difficulty", 3)
    prompt = f"""Generate a new {level} style math competition problem on the topic of {topic} at difficulty level {difficulty}/5.

Return ONLY valid JSON in this exact format:
{{"question": "...", "answer": "...", "solution": "...", "level": "{level}", "topic": "{topic}", "difficulty": {difficulty}}}

Make it original, interesting, and appropriate for competition math. Use LaTeX for math."""
    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        )
        text = response.content[0].text.strip()
        # Extract JSON
        start = text.find("{")
        end = text.rfind("}") + 1
        problem_data = json.loads(text[start:end])
        problem_data["id"] = 9000 + len(PROBLEMS)
        problem_data["choices"] = None
        return jsonify(problem_data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    print(f"\n🎯 Math Competition Tutor running at http://localhost:{port}\n")
    app.run(debug=False, port=port)
