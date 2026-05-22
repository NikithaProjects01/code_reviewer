# AI-Powered Automated Code Reviewer

This project provides a simple Python-based automated code reviewer that inspects source code, identifies common issues, and generates a JSON review report. It includes both a **command-line interface** and a **modern web UI** for reviewing code.

## Features

- 🔍 **Multi-language Support**: Python, JavaScript, Java, C++, C, Go, Ruby
- 🛡️ **Security Analysis**: Detects hardcoded credentials, dangerous functions, and security vulnerabilities
- ⚡ **Performance Optimization**: Identifies inefficient patterns and suggests improvements
- 📖 **Code Quality**: Checks for readability issues, missing documentation, and best practices
- 🎨 **Modern Web UI**: Beautiful, responsive interface with real-time code analysis
- 📊 **Detailed Reports**: Line-by-line issue tracking with severity levels and recommendations

## Project Structure

- `main.py` - Entry point for CLI user input and review orchestration.
- `server.py` - Web server with modern UI for browser-based code review.
- `reviewer.py` - Core review logic for syntax, security, performance, and readability.
- `utils.py` - Input validation and preprocessing.
- `report_generator.py` - JSON report generation and saving.
- `data/sample_code.py` - Sample code to test the reviewer.
- `output/review_report.json` - Generated review report output.

## Usage

### Web UI (Recommended)

Start the web server and open your browser:

```bash
python server.py
```

Then navigate to **http://localhost:8000/** in your browser.

The web UI provides:
- 📝 Code editor with syntax highlighting
- 📊 Visual score display with color-coded severity indicators
- 🎯 Interactive tabs for comparing original vs optimized code
- 📋 Copy-to-clipboard functionality for JSON results
- ✨ Modern, responsive design with animations

### Command-line mode

#### Default behavior
- Run `python main.py` without arguments to automatically review `data/sample_code.py`.
- This avoids waiting for input during initial setup and generates a report immediately.

#### Review a file:
```bash
python main.py --file data/sample_code.py --language python
```

#### Review a code string:
```bash
python main.py --code "print(\"hello\")" --language python
```

#### Enter interactive mode:
```bash
python main.py --interactive
```

### Expected fallback
- If no code is available and the sample file is missing, the tool returns:
  ```json
  {
    "status": "invalid_input",
    "message": "No valid source code provided for review."
  }
  ```

## Issue Types Detected

| Type | Description |
|------|-------------|
| 🔒 **Security** | Hardcoded credentials, dangerous functions (eval, exec), insecure comparisons |
| 🐛 **Bug** | Syntax errors, division by zero, infinite loops, missing error handling |
| ⚡ **Performance** | Inefficient loops, duplicate code, unnecessary operations |
| 📖 **Readability** | Missing docstrings, variable shadowing, unused variables, lack of comments |

## Severity Levels

- **Critical**: Issues that could cause security vulnerabilities or crashes
- **High**: Significant problems that need immediate attention
- **Medium**: Issues that affect code quality and should be addressed
- **Low**: Minor improvements for better maintainability

## Notes

- Input handling is case-insensitive for file mode and language selection.
- The reviewer preserves original code functionality and avoids inventing issues.
- Invalid or empty code returns an `invalid_input` JSON response.
- The web UI automatically loads sample code on first visit for easy testing.
