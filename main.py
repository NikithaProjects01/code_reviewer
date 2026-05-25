import argparse
import json
from pathlib import Path
from reviewer import review_code
from utils import validate_input, preprocess_code, normalize_language
from report_generator import save_report

SUPPORTED_LANGUAGES = {"python", "javascript", "java", "c++", "c", "go", "ruby"}
DEFAULT_SAMPLE_PATH = Path(__file__).resolve().parent / "data" / "sample_code.py"


def load_code_from_file(path):
    file_path = Path(path)
    if not file_path.exists() or not file_path.is_file():
        return None, {
            "status": "invalid_input",
            "message": "Invalid file path provided."
        }
    return file_path.read_text(encoding="utf-8"), {"status": "valid"}


def get_cli_arguments():
    parser = argparse.ArgumentParser(description="Run the automated code reviewer.")
    parser.add_argument("--file", "-f", help="Path to the source code file to review.")
    parser.add_argument("--language", "-l", help="Programming language of the source code.")
    parser.add_argument("--code", "-c", help="Source code string to review.")
    parser.add_argument("--interactive", "-i", action="store_true", help="Enter interactive code input mode.")
    return parser.parse_args()


def interactive_input():
    code = input("Enter source code (or type 'FILE' to load from file):\n")
    if code.strip().upper() == "FILE":
        path = input("Enter file path: ").strip()
        code, validation = load_code_from_file(path)
        if validation.get("status") == "invalid_input":
            return None, None, validation
    language = input("Programming language: ").strip()
    return code, language, {"status": "valid"}


def load_default_sample():
    if DEFAULT_SAMPLE_PATH.exists():
        return DEFAULT_SAMPLE_PATH.read_text(encoding="utf-8"), "python"
    return None, None


def main():
    args = get_cli_arguments()
    code = None
    language = None

    if args.interactive:
        code, language, validation = interactive_input()
        if validation.get("status") == "invalid_input":
            print(json.dumps(validation, indent=2))
            return
    elif args.file:
        code, validation = load_code_from_file(args.file)
        if validation.get("status") == "invalid_input":
            print(json.dumps(validation, indent=2))
            return
        language = args.language
    elif args.code:
        code = args.code
        language = args.language
    else:
        code, language = load_default_sample()
        if code is None:
            print(json.dumps({
                "status": "invalid_input",
                "message": "No valid source code provided for review."
            }, indent=2))
            return

    validation = validate_input(code)
    if validation.get("status") == "invalid_input":
        print(json.dumps(validation, indent=2))
        return

    language = normalize_language(language)
    if language not in SUPPORTED_LANGUAGES:
        print(json.dumps({
            "status": "invalid_input",
            "message": "Unsupported or missing programming language."
        }, indent=2))
        return

    code = preprocess_code(code)
    review = review_code(code, language)
    print(json.dumps(review, indent=2))
    save_report(review)


if __name__ == "__main__":
    main()
