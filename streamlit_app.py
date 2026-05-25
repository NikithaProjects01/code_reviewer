import json
from pathlib import Path

import streamlit as st

from reviewer import review_code
from utils import normalize_language, preprocess_code, validate_input


SUPPORTED_LANGUAGES = ["python", "javascript", "java", "c++", "c", "go", "ruby"]
DEFAULT_SAMPLE_PATH = Path(__file__).resolve().parent / "data" / "sample_code.py"


def load_default_sample():
    if DEFAULT_SAMPLE_PATH.exists():
        return DEFAULT_SAMPLE_PATH.read_text(encoding="utf-8")
    return "def calculate_average(numbers):\n    total = 0\n    for i in range(len(numbers)):\n        total = total + numbers[i]\n    return total / len(numbers)\n"


def severity_counts(issues):
    counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    for issue in issues:
        severity = issue.get("severity", "Low")
        if severity in counts:
            counts[severity] += 1
    return counts


def render_review(review):
    issues = review.get("issues", [])
    counts = severity_counts(issues)

    score_text = review.get("overall_score", "-")
    verdict = review.get("final_verdict", "Pending Review")

    score_col, verdict_col = st.columns([1, 2])
    score_col.metric("Score", score_text)
    verdict_col.metric("Verdict", verdict)

    st.write(review.get("code_summary", "Review complete."))

    if issues:
        critical, high, medium, low = st.columns(4)
        critical.metric("Critical", counts["Critical"])
        high.metric("High", counts["High"])
        medium.metric("Medium", counts["Medium"])
        low.metric("Low", counts["Low"])

        st.subheader("Issues")
        st.dataframe(
            [
                {
                    "Line": issue.get("line_number", ""),
                    "Severity": issue.get("severity", ""),
                    "Type": issue.get("issue_type", ""),
                    "Description": issue.get("description", ""),
                    "Recommendation": issue.get("recommendation", ""),
                }
                for issue in issues
            ],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.success("No issues found.")

    st.subheader("Optimized Code")
    st.code(review.get("optimized_code", ""), language="python")

    with st.expander("Raw JSON Result"):
        st.json(review)
        st.download_button(
            "Download JSON",
            json.dumps(review, indent=2),
            file_name="review_report.json",
            mime="application/json",
        )


st.set_page_config(page_title="AI Code Reviewer", page_icon="CR", layout="wide")

st.title("AI Code Reviewer")

with st.sidebar:
    language = st.selectbox("Language", SUPPORTED_LANGUAGES, index=0)
    analyze = st.button("Review Code", type="primary", use_container_width=True)

code = st.text_area(
    "Source Code",
    value=load_default_sample(),
    height=360,
)

if analyze:
    normalized_language = normalize_language(language)
    processed_code = preprocess_code(code)
    validation = validate_input(processed_code)

    if validation["status"] != "valid":
        st.error(validation["message"])
    else:
        with st.spinner("Reviewing code..."):
            result = review_code(processed_code, normalized_language)
        render_review(result)
else:
    st.info("Paste code, choose a language, and run the review.")
