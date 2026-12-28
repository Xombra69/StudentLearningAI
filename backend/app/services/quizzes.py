from app.agents import quiz_agent

SIZES = (5, 10, 15)


def verdict(percent):
    if percent >= 75:
        return "🎉 Great work!"
    return "💪 Nearly there." if percent >= 60 else "📚 Keep practising. Review the answers below."


def review(questions, answers):
    """Score, verdict and each question with the answer that was given."""
    score, _ = quiz_agent.evaluate(questions, answers)
    percent = round(100 * score / len(questions))
    return {"score": score, "total": len(questions), "percent": percent,
            "verdict": verdict(percent),
            "questions": [{**q, "given": given, "correct": given == q["answer"]}
                          for q, given in zip(questions, answers)]}
