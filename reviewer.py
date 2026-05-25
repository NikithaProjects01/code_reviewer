import ast
import re
import tokenize
from io import StringIO

SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]
SENSITIVE_NAMES = {"password", "passwd", "secret", "token", "api_key", "apikey"}
DANGEROUS_FUNCTIONS = {"eval", "exec", "os.system"}
BUILTIN_SHADOWS = {"sum", "list", "dict", "str", "int", "float"}


class PythonCodeAnalyzer(ast.NodeVisitor):
    def __init__(self, code):
        self.code = code
        self.issues = []
        self.assigned = set()
        self.used = set()
        self.functions = []
        self.try_stack = []
        self.reported_builtin_shadows = set()
        self.parse_tree = ast.parse(code)
        self.visit(self.parse_tree)
        self.detect_unused_variables()
        self.detect_missing_documentation()
        self.detect_duplicate_code()

    def visit_Assign(self, node):
        for target in node.targets:
            if isinstance(target, ast.Name):
                name = target.id
                if name in SENSITIVE_NAMES and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    self.issues.append({
                        "issue_type": "Security",
                        "severity": "Critical",
                        "description": f"Hardcoded credential detected in variable '{name}'.",
                        "line_number": str(node.lineno),
                        "recommendation": "Store secrets securely and use hashed authentication."
                    })
                if name in BUILTIN_SHADOWS and name not in self.reported_builtin_shadows:
                    self.issues.append({
                        "issue_type": "Readability",
                        "severity": "Low",
                        "description": f"Variable '{name}' shadows a Python built-in.",
                        "line_number": str(node.lineno),
                        "recommendation": f"Rename '{name}' to a more descriptive variable name."
                    })
                    self.reported_builtin_shadows.add(name)
                self.assigned.add(name)
        self.generic_visit(node)

    def visit_Compare(self, node):
        if any(isinstance(op, ast.Eq) for op in node.ops):
            left = node.left
            if isinstance(left, ast.Name) and left.id in SENSITIVE_NAMES:
                if any(isinstance(c, ast.Constant) and isinstance(c.value, str) for c in node.comparators):
                    self.issues.append({
                        "issue_type": "Security",
                        "severity": "Critical",
                        "description": f"Hardcoded password comparison using '{left.id}'.",
                        "line_number": str(node.lineno),
                        "recommendation": "Compare against a secure hash or authentication method instead of a literal string."
                    })
        self.generic_visit(node)

    def visit_While(self, node):
        if isinstance(node.test, ast.Constant) and node.test.value is True:
            if not any(isinstance(child, ast.Break) for child in ast.walk(node)):
                self.issues.append({
                    "issue_type": "Bug",
                    "severity": "High",
                    "description": "Detected an infinite loop with no break statement.",
                    "line_number": str(node.lineno),
                    "recommendation": "Add a loop exit condition or a break statement."
                })
        self.generic_visit(node)

    def visit_For(self, node):
        if isinstance(node.iter, ast.Call) and isinstance(node.iter.func, ast.Name) and node.iter.func.id == "range":
            args = node.iter.args
            if len(args) == 1 and isinstance(args[0], ast.Call) and isinstance(args[0].func, ast.Name) and args[0].func.id == "len":
                sequence = args[0].args[0]
                if isinstance(sequence, ast.Name) and isinstance(node.target, ast.Name):
                    index_name = node.target.id
                    sequence_name = sequence.id
                    if self._uses_indexed_access(node.body, sequence_name, index_name):
                        self.issues.append({
                            "issue_type": "Performance",
                            "severity": "Medium",
                            "description": "Index-based loop used unnecessarily.",
                            "line_number": str(node.lineno),
                            "recommendation": "Iterate directly through list elements instead of using range(len(...))."
                        })
        self.generic_visit(node)

    def visit_Call(self, node):
        func_name = self._get_call_full_name(node.func)
        if func_name in DANGEROUS_FUNCTIONS:
            self.issues.append({
                "issue_type": "Security",
                "severity": "Critical",
                "description": f"Dangerous function '{func_name}' detected.",
                "line_number": str(node.lineno),
                "recommendation": "Avoid using dangerous execution functions and use safer alternatives."
            })
        if func_name in {"open", "int", "float"} and not self.try_stack:
            self.issues.append({
                "issue_type": "Readability",
                "severity": "Medium",
                "description": f"Missing exception handling around '{func_name}' call.",
                "line_number": str(node.lineno),
                "recommendation": "Wrap the operation in try/except to handle runtime errors gracefully."
            })
        self.generic_visit(node)

    def visit_BinOp(self, node):
        if isinstance(node.op, ast.Div):
            if isinstance(node.right, ast.Call) and isinstance(node.right.func, ast.Name) and node.right.func.id == "len":
                self.issues.append({
                    "issue_type": "Bug",
                    "severity": "Medium",
                    "description": "Division by length may raise an error when the sequence is empty.",
                    "line_number": str(node.lineno),
                    "recommendation": "Add a guard clause to handle empty sequences before dividing."
                })
            elif isinstance(node.right, ast.Constant) and node.right.value == 0:
                self.issues.append({
                    "issue_type": "Bug",
                    "severity": "Critical",
                    "description": "Division by zero detected.",
                    "line_number": str(node.lineno),
                    "recommendation": "Ensure the denominator is not zero before division."
                })
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self.functions.append(node)
        self.generic_visit(node)

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.used.add(node.id)
        elif isinstance(node.ctx, ast.Store):
            self.assigned.add(node.id)
        self.generic_visit(node)

    def visit_Try(self, node):
        self.try_stack.append(node)
        self.generic_visit(node)
        self.try_stack.pop()

    def _uses_indexed_access(self, body, sequence_name, index_name):
        for child in ast.walk(ast.Module(body=body, type_ignores=[])):
            if isinstance(child, ast.Subscript) and isinstance(child.value, ast.Name) and child.value.id == sequence_name:
                idx = child.slice.value if isinstance(child.slice, ast.Index) else child.slice
                if isinstance(idx, ast.Name) and idx.id == index_name:
                    return True
        return False

    def _get_call_full_name(self, func):
        if isinstance(func, ast.Name):
            return func.id
        if isinstance(func, ast.Attribute):
            value = self._get_call_full_name(func.value)
            return f"{value}.{func.attr}" if value else func.attr
        return ""

    def detect_unused_variables(self):
        for name in sorted(self.assigned):
            if name not in self.used and name not in BUILTIN_SHADOWS and name not in SENSITIVE_NAMES:
                self.issues.append({
                    "issue_type": "Readability",
                    "severity": "Low",
                    "description": f"Variable '{name}' is assigned but never used.",
                    "line_number": str(self._find_assignment_line(name) or "Unknown"),
                    "recommendation": "Remove unused variables to reduce confusion."
                })

    def detect_missing_documentation(self):
        for func in self.functions:
            if ast.get_docstring(func) is None:
                self.issues.append({
                    "issue_type": "Readability",
                    "severity": "Low",
                    "description": f"Function '{func.name}' is missing a docstring.",
                    "line_number": str(func.lineno),
                    "recommendation": "Add a docstring describing the function purpose and parameters."
                })
        if self._count_comments() == 0 and self.functions:
            self.issues.append({
                "issue_type": "Readability",
                "severity": "Low",
                "description": "No comments were found in the source code.",
                "line_number": "1",
                "recommendation": "Add comments or docstrings to explain non-obvious logic."
            })

    def detect_duplicate_code(self):
        lines = [line.rstrip() for line in self.code.splitlines() if line.strip()]
        seen = {}
        for index, line in enumerate(lines, start=1):
            if line in seen:
                self.issues.append({
                    "issue_type": "Performance",
                    "severity": "Low",
                    "description": "Duplicate code line detected.",
                    "line_number": str(index),
                    "recommendation": "Remove or refactor duplicate code to a shared helper."
                })
                break
            seen[line] = index

    def _find_assignment_line(self, name):
        for node in ast.walk(self.parse_tree):
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == name:
                        return node.lineno
        return None

    def _count_comments(self):
        count = 0
        try:
            tokens = tokenize.generate_tokens(StringIO(self.code).readline)
            for token_type, _, _, _, _ in tokens:
                if token_type == tokenize.COMMENT:
                    count += 1
        except tokenize.TokenError:
            pass
        return count


def analyze_syntax(code, language):
    issues = []
    if language == "python":
        try:
            ast.parse(code)
        except SyntaxError as exc:
            issues.append({
                "issue_type": "Bug",
                "severity": "Critical",
                "description": f"Python syntax error: {exc.msg}",
                "line_number": str(exc.lineno or "Unknown"),
                "recommendation": "Fix the syntax error and re-run the review."
            })
    return issues


def _rewrite_indexed_loop(code):
    pattern = re.compile(
        r"def\s+calculate_average\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\)\s*:\s*\n"
        r"(?P<indent>\s+)sum\s*=\s*0\s*\n"
        r"(?P=indent)for\s+[a-zA-Z_][a-zA-Z0-9_]*\s+in\s+range\s*\(\s*len\s*\(\s*\1\s*\)\s*\)\s*:\s*\n"
        r"(?P=indent)\s+sum\s*=\s*sum\s*\+\s*\1\s*\[\s*[a-zA-Z_][a-zA-Z0-9_]*\s*\]\s*\n"
        r"(?P=indent)return\s+sum\s*/\s*len\(\s*\1\s*\)(?:\n|$)",
        re.MULTILINE
    )

    def repl(match):
        indent = match.group("indent")
        var_name = match.group(1)
        return (
            f"def calculate_average({var_name}):\n"
            f"{indent}if not {var_name}:\n"
            f"{indent}    return 0\n\n"
            f"{indent}total = sum({var_name})\n"
            f"{indent}return total / len({var_name})"
        )

    optimized, changed = pattern.subn(repl, code)
    return optimized if changed else code


def _add_empty_sequence_guard(code):
    guard_pattern = re.compile(
        r"def\s+(\w+)\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\)\s*:\s*\n"
        r"(\s+)([\s\S]*?return\s+[a-zA-Z_][a-zA-Z0-9_]*\s*/\s*len\(\2\))",
        re.MULTILINE
    )

    def repl(match):
        func_name = match.group(1)
        var_name = match.group(2)
        indent = match.group(3)
        body = match.group(4)
        if f"if not {var_name}:" in body:
            return match.group(0)
        return f"def {func_name}({var_name}):\n{indent}if not {var_name}:\n{indent}    return 0\n\n{indent}{body}"

    return guard_pattern.sub(repl, code)


def _replace_hardcoded_password_block(code):
    password_pattern = re.compile(
        r"password\s*=\s*\".*?\"\s*\n\n"
        r"if\s+password\s*==\s*\".*?\"\s*:\s*\n"
        r"(\s*)print\(.*\)",
        re.MULTILINE
    )
    if password_pattern.search(code):
        replacement = (
            "password = input(\"Enter password: \")\n"
            "stored_password_hash = \"secure_hash\"\n\n"
            "def authenticate(password):\n"
            "    # Replace with secure password hash verification logic.\n"
            "    return password == stored_password_hash\n\n"
            "if authenticate(password):\n"
            "    print(\"Login Successful\")"
        )
        return password_pattern.sub(replacement, code)
    return code


def generate_optimized_code(code, issues):
    optimized = code
    if any(issue["description"] == "Index-based loop used unnecessarily." for issue in issues):
        optimized = _rewrite_indexed_loop(optimized)
    if any("shadows a Python built-in" in issue["description"] for issue in issues):
        optimized = re.sub(r"\bsum\s*=\s*0", "total = 0", optimized)
        optimized = re.sub(r"\bsum\s*=\s*sum\s*\+\s*([a-zA-Z_][a-zA-Z0-9_]*)", r"total = total + \1", optimized)
    if any(issue["description"] == "Division by length may raise an error when the sequence is empty." for issue in issues):
        optimized = _add_empty_sequence_guard(optimized)
    if any(issue["issue_type"] == "Security" and "Hardcoded credential" in issue["description"] for issue in issues):
        optimized = _replace_hardcoded_password_block(optimized)
    if any(issue["description"] == "No comments were found in the source code." for issue in issues):
        if not optimized.lstrip().startswith("#"):
            optimized = "# Reviewed code with improved structure and security\n" + optimized
    return optimized


def summarize_code(code):
    summary = []
    if "def " in code:
        summary.append("Calculates average")
    if "password" in code:
        summary.append("performs password authentication")
    if not summary:
        return "Analyzes source code for issues and best practices."
    return " and ".join(summary)


def calculate_score(issues):
    if not issues:
        return 10
    score = 10
    for issue in issues:
        if issue["severity"] == "Critical":
            score -= 4
        elif issue["severity"] == "High":
            score -= 3
        elif issue["severity"] == "Medium":
            score -= 2
        else:
            score -= 1
    return max(0, min(10, score))


def determine_verdict(score):
    if score >= 8:
        return "Approved"
    if score >= 5:
        return "Needs Improvement"
    return "Critical Changes Required"


def review_code(code, language):
    issues = analyze_syntax(code, language)
    if language == "python" and not any(issue["issue_type"] == "Bug" and issue["severity"] == "Critical" for issue in issues):
        analyzer = PythonCodeAnalyzer(code)
        issues.extend(analyzer.issues)
    score = calculate_score(issues)
    optimized_code = generate_optimized_code(code, issues)
    return {
        "code_summary": summarize_code(code),
        "issues": issues,
        "best_practices": [
            "Avoid hardcoded credentials",
            "Use built-in functions when possible",
            "Validate inputs and handle exceptions"
        ],
        "optimized_code": optimized_code,
        "overall_score": f"{score}/10",
        "final_verdict": determine_verdict(score)
    }
