import re


def validate_input(code):
    if not code or not code.strip():
        return {
            "status": "invalid_input",
            "message": "No valid source code provided for review."
        }
    return {"status": "valid"}


def preprocess_code(code):
    if code is None:
        return ""
    code = code.strip()
    code = code.replace("\r\n", "\n")
    code = code.rstrip() + "\n"
    return code


def normalize_language(language):
    if not language:
        return ""
    return language.strip().lower()


def is_python_code(code):
    return bool(re.search(r"\bdef\s+\w+\s*\(|\bclass\s+\w+", code))
