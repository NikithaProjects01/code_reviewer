from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
import json
import html

from reviewer import review_code
from utils import validate_input, preprocess_code, normalize_language

SUPPORTED_LANGUAGES = {"python", "javascript", "java", "c++", "c", "go", "ruby"}
DEFAULT_SAMPLE_PATH = Path(__file__).resolve().parent / "data" / "sample_code.py"
PORT = 8000


def load_default_sample():
    if DEFAULT_SAMPLE_PATH.exists():
        return DEFAULT_SAMPLE_PATH.read_text(encoding="utf-8"), "python"
    return "", ""


def get_severity_color(severity):
    colors = {
        "Critical": "#dc2626",
        "High": "#ea580c",
        "Medium": "#ca8a04",
        "Low": "#2563eb"
    }
    return colors.get(severity, "#6b7280")


def get_severity_bg(severity):
    colors = {
        "Critical": "#fef2f2",
        "High": "#fff7ed",
        "Medium": "#fefce8",
        "Low": "#eff6ff"
    }
    return colors.get(severity, "#f9fafb")


def get_issue_type_icon(issue_type):
    icons = {
        "Security": "🔒",
        "Bug": "🐛",
        "Performance": "⚡",
        "Readability": "📖"
    }
    return icons.get(issue_type, "📋")


def get_verdict_color(verdict):
    if "Approved" in verdict:
        return "#16a34a"
    elif "Improvement" in verdict:
        return "#ca8a04"
    elif "Critical" in verdict:
        return "#dc2626"
    return "#6b7280"


def render_page(code, language, review):
    preview_code = html.escape(code)
    review_json = html.escape(json.dumps(review, indent=2))
    language_value = html.escape(language or "python")
    issues = review.get("issues", [])
    
    # Count issues by severity
    severity_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
    for issue in issues:
        sev = issue.get("severity", "Low")
        if sev in severity_counts:
            severity_counts[sev] += 1
    
    issue_rows = "".join(
        f"<tr>"
        f"<td><span style='font-family: monospace; background: #f3f4f6; padding: 2px 8px; border-radius: 6px; font-size: 13px;'>{html.escape(issue.get('line_number', ''))}</span></td>"
        f"<td><span style='background: {get_severity_bg(issue.get('severity', ''))}; color: {get_severity_color(issue.get('severity', ''))}; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600;'>{html.escape(issue.get('severity', ''))}</span></td>"
        f"<td><span style='display: flex; align-items: center; gap: 6px;'>{get_issue_type_icon(issue.get('issue_type', ''))} {html.escape(issue.get('issue_type', ''))}</span></td>"
        f"<td>{html.escape(issue.get('description', ''))}</td>"
        f"<td><span style='color: #16a34a; font-size: 13px;'>💡 {html.escape(issue.get('recommendation', ''))}</span></td>"
        f"</tr>"
        for issue in issues
    )
    if not issue_rows:
        issue_rows = "<tr><td colspan='5' style='text-align: center; padding: 40px; color: #6b7280;'><div style='font-size: 48px; margin-bottom: 12px;'>✨</div>No issues found. Great code!</td></tr>"

    best_practices = review.get("best_practices", [])
    best_practices_html = "".join(
        f"<li style='padding: 10px 16px; margin-bottom: 8px; background: #f0fdf4; border-left: 4px solid #16a34a; border-radius: 0 8px 8px 0; list-style: none;'>✅ {html.escape(item)}</li>" 
        for item in best_practices
    ) or "<li style='color: #6b7280; padding: 10px 0;'>No best practices available.</li>"

    optimized_code = review.get("optimized_code", "")
    overall_score = review.get("overall_score", "")
    final_verdict = review.get("final_verdict", "")
    summary = review.get("code_summary", "")
    
    # Calculate score number for visualization
    score_num = 0
    if overall_score and "/" in overall_score:
        try:
            score_num = int(overall_score.split("/")[0])
        except:
            pass
    
    # Score color
    if score_num >= 8:
        score_color = "#16a34a"
    elif score_num >= 5:
        score_color = "#ca8a04"
    else:
        score_color = "#dc2626"

    # Build the HTML parts
    stats_html = ""
    if issues:
        crit_color = get_severity_color("Critical")
        high_color = get_severity_color("High")
        med_color = get_severity_color("Medium")
        low_color = get_severity_color("Low")
        stats_html = f'''<div class="stats-grid">
          <div class="stat-card"><div class="stat-number" style="color: {crit_color}">{severity_counts["Critical"]}</div><div class="stat-label">Critical</div></div>
          <div class="stat-card"><div class="stat-number" style="color: {high_color}">{severity_counts["High"]}</div><div class="stat-label">High</div></div>
          <div class="stat-card"><div class="stat-number" style="color: {med_color}">{severity_counts["Medium"]}</div><div class="stat-label">Medium</div></div>
          <div class="stat-card"><div class="stat-number" style="color: {low_color}">{severity_counts["Low"]}</div><div class="stat-label">Low</div></div>
        </div>'''
    
    summary_text = html.escape(summary) if summary else "The review will describe detected issues and generate optimized code."
    
    # Build issues section
    issues_section = ""
    if issues:
        issues_section = f'''
    <div class="grid animate-in" style="animation-delay: 0.2s;">
      <section class="panel">
        <h2>📋 Review Summary</h2>
        {stats_html}
        <p style="color: var(--gray-600); line-height: 1.6;">{summary_text}</p>
        <div style="margin-top: 20px;"><h3>✅ Best Practices</h3><ul style="padding: 0; margin: 0;">{best_practices_html}</ul></div>
      </section>

      <section class="panel">
        <h2>🐛 Issues Found</h2>
        <table>
          <thead><tr><th>Line</th><th>Severity</th><th>Type</th><th>Description</th><th>Recommendation</th></tr></thead>
          <tbody>{issue_rows}</tbody>
        </table>
      </section>
    </div>'''
    
    # Build optimized code section
    optimized_section = ""
    if optimized_code:
        optimized_section = f'''
    <section class="panel full animate-in" style="animation-delay: 0.3s;">
      <h2>✨ Optimized Code</h2>
      <div class="tabs">
        <button class="tab-btn active" onclick="switchTab('optimized', this)">Optimized</button>
        <button class="tab-btn" onclick="switchTab('original', this)">Original</button>
      </div>
      <pre id="codeDisplay" class="tab-content active">{html.escape(optimized_code)}</pre>
      <pre id="originalCode" class="tab-content" style="display:none;">{preview_code}</pre>
    </section>'''
    
    # Build JSON section
    json_section = ""
    if review and review.get("status") != "invalid_input":
        json_section = f'''
    <section class="panel full animate-in" style="animation-delay: 0.4s;">
      <h2>📄 Raw JSON Result</h2>
      <div class="tabs">
        <button class="tab-btn active" onclick="switchJsonTab('formatted', this)">Formatted</button>
        <button class="tab-btn" onclick="switchJsonTab('raw', this)">Raw</button>
        <button class="tab-btn" onclick="copyJson()">📋 Copy</button>
      </div>
      <pre id="jsonFormatted" class="tab-content active" style="max-height: 400px; overflow-y: auto;">{review_json}</pre>
      <pre id="jsonRaw" class="tab-content" style="display:none; max-height: 400px; overflow-y: auto;">{html.escape(json.dumps(review))}</pre>
    </section>'''
    
    score_display = overall_score if overall_score else '-'
    verdict_display = final_verdict or 'Pending Review'
    verdict_bg = get_verdict_color(final_verdict) + "20" if final_verdict else "#f3f4f6"
    verdict_text_color = get_verdict_color(final_verdict) if final_verdict else "#6b7280"
    
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI Code Reviewer - Automated Code Analysis</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {{
      --primary: #2563eb;
      --primary-dark: #1d4ed8;
      --primary-light: #eff6ff;
      --success: #16a34a;
      --warning: #ca8a04;
      --danger: #dc2626;
      --orange: #ea580c;
      --gray-50: #f9fafb;
      --gray-100: #f3f4f6;
      --gray-200: #e5e7eb;
      --gray-300: #d1d5db;
      --gray-600: #4b5563;
      --gray-700: #374151;
      --gray-800: #1f2937;
      --gray-900: #111827;
    }}
    
    * {{ box-sizing: border-box; }}
    
    body {{ 
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; 
      margin: 0; 
      background: linear-gradient(135deg, #f0f4f9 0%, #e0e7ff 100%); 
      color: var(--gray-900);
      min-height: 100vh;
    }}
    
    .page {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px; }}
    
    /* Header */
    header {{ 
      display: flex; 
      flex-wrap: wrap; 
      justify-content: space-between; 
      gap: 24px; 
      align-items: center; 
      margin-bottom: 32px;
      padding: 24px;
      background: white;
      border-radius: 20px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.06);
    }}
    
    .header-title h1 {{ 
      margin: 0; 
      font-size: 2rem; 
      font-weight: 800;
      background: linear-gradient(135deg, var(--primary), #7c3aed);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }}
    
    .header-title .subtitle {{ 
      color: var(--gray-600); 
      max-width: 600px; 
      line-height: 1.6;
      margin-top: 8px;
      font-size: 14px;
    }}
    
    .header-badge {{
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 10px 20px;
      background: var(--primary-light);
      border-radius: 12px;
      font-size: 13px;
      color: var(--primary);
      font-weight: 500;
    }}
    
    .header-badge a {{
      color: var(--primary);
      text-decoration: none;
      font-weight: 600;
    }}
    
    /* Panels */
    .panel {{ 
      background: white; 
      border-radius: 16px; 
      box-shadow: 0 4px 20px rgba(0,0,0,0.06); 
      padding: 28px; 
      margin-bottom: 24px;
      border: 1px solid var(--gray-100);
    }}
    
    .panel h2 {{
      margin: 0 0 20px 0;
      font-size: 1.25rem;
      font-weight: 700;
      color: var(--gray-800);
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    
    .panel h3 {{
      margin: 0 0 12px 0;
      font-size: 1rem;
      font-weight: 600;
      color: var(--gray-700);
    }}
    
    /* Form Elements */
    label {{ 
      display: block; 
      margin-bottom: 8px; 
      font-weight: 600; 
      color: var(--gray-700);
      font-size: 14px;
    }}
    
    input, select {{ 
      width: 100%; 
      border-radius: 10px; 
      border: 2px solid var(--gray-200); 
      font: inherit;
      padding: 12px 16px;
      font-size: 14px;
      transition: all 0.2s ease;
    }}
    
    input:focus, select:focus {{
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 4px rgba(37, 99, 235, 0.1);
    }}
    
    textarea {{ 
      width: 100%; 
      border-radius: 10px; 
      border: 2px solid var(--gray-200);
      padding: 16px;
      resize: vertical; 
      font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
      font-size: 13px; 
      line-height: 1.6;
      min-height: 280px;
      transition: all 0.2s ease;
      background: var(--gray-50);
    }}
    
    textarea:focus {{
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 4px rgba(37, 99, 235, 0.1);
      background: white;
    }}
    
    button {{ 
      background: linear-gradient(135deg, var(--primary), #7c3aed);
      color: white; 
      border: none; 
      padding: 14px 32px; 
      border-radius: 12px;
      cursor: pointer; 
      font-weight: 700; 
      font-size: 15px;
      transition: all 0.2s ease;
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }}
    
    button:hover {{ 
      transform: translateY(-2px);
      box-shadow: 0 8px 24px rgba(37, 99, 235, 0.3);
    }}
    
    button:active {{
      transform: translateY(0);
    }}
    
    /* Grid */
    .grid {{ 
      display: grid; 
      gap: 24px; 
      grid-template-columns: 1fr 1fr; 
    }}
    
    .full {{ grid-column: span 2; }}
    
    /* Score Display */
    .score-display {{
      display: flex;
      align-items: center;
      gap: 16px;
    }}
    
    .score-circle {{
      width: 64px;
      height: 64px;
      border-radius: 50%;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 20px;
      font-weight: 800;
      background: var(--gray-100);
      position: relative;
    }}
    
    .score-circle::after {{
      content: '/10';
      position: absolute;
      bottom: -4px;
      right: -4px;
      font-size: 10px;
      font-weight: 600;
      color: var(--gray-500);
    }}
    
    .verdict-badge {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 6px 14px;
      border-radius: 20px;
      font-size: 13px;
      font-weight: 600;
    }}
    
    /* Table */
    table {{ 
      width: 100%; 
      border-collapse: collapse; 
      margin-top: 8px;
    }}
    
    th {{ 
      text-align: left; 
      padding: 12px 16px; 
      background: var(--gray-50); 
      color: var(--gray-600);
      font-weight: 600;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      border-bottom: 2px solid var(--gray-200);
    }}
    
    td {{ 
      padding: 14px 16px; 
      border-bottom: 1px solid var(--gray-100);
      font-size: 14px;
      vertical-align: middle;
    }}
    
    tr:hover td {{
      background: var(--gray-50);
    }}
    
    tr:last-child td {{
      border-bottom: none;
    }}
    
    /* Code Block */
    pre {{ 
      background: var(--gray-900); 
      color: #e5e7eb; 
      padding: 20px; 
      border-radius: 12px; 
      overflow-x: auto; 
      margin: 0;
      font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace;
      font-size: 13px;
      line-height: 1.6;
    }}
    
    /* Summary Stats */
    .stats-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 20px;
    }}
    
    .stat-card {{
      background: var(--gray-50);
      border-radius: 12px;
      padding: 16px;
      text-align: center;
    }}
    
    .stat-number {{
      font-size: 28px;
      font-weight: 800;
      line-height: 1;
    }}
    
    .stat-label {{
      font-size: 12px;
      color: var(--gray-500);
      margin-top: 4px;
      font-weight: 500;
    }}
    
    /* Tabs */
    .tabs {{
      display: flex;
      gap: 4px;
      margin-bottom: 20px;
      background: var(--gray-100);
      border-radius: 10px;
      padding: 4px;
    }}
    
    .tab-btn {{
      flex: 1;
      padding: 10px 16px;
      border: none;
      background: transparent;
      border-radius: 8px;
      cursor: pointer;
      font-weight: 600;
      font-size: 13px;
      color: var(--gray-600);
      transition: all 0.2s ease;
    }}
    
    .tab-btn.active {{
      background: white;
      color: var(--primary);
      box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    }}
    
    .tab-content {{
      display: none;
    }}
    
    .tab-content.active {{
      display: block;
    }}
    
    /* Animations */
    @keyframes fadeInUp {{
      from {{
        opacity: 0;
        transform: translateY(20px);
      }}
      to {{
        opacity: 1;
        transform: translateY(0);
      }}
    }}
    
    .animate-in {{
      animation: fadeInUp 0.4s ease-out;
    }}
    
    /* Responsive */
    @media (max-width: 900px) {{ 
      .grid {{ grid-template-columns: 1fr; }} 
      .full {{ grid-column: auto; }}
      .stats-grid {{ grid-template-columns: repeat(2, 1fr); }}
      header {{ flex-direction: column; align-items: flex-start; }}
    }}
    
    @media (max-width: 600px) {{
      .page {{ padding: 16px; }}
      .panel {{ padding: 20px; }}
      .stats-grid {{ grid-template-columns: 1fr; }}
    }}
    
    /* Scrollbar */
    ::-webkit-scrollbar {{
      width: 8px;
      height: 8px;
    }}
    
    ::-webkit-scrollbar-track {{
      background: var(--gray-100);
      border-radius: 4px;
    }}
    
    ::-webkit-scrollbar-thumb {{
      background: var(--gray-300);
      border-radius: 4px;
    }}
    
    ::-webkit-scrollbar-thumb:hover {{
      background: var(--gray-400);
    }}
    
    /* Toast notification */
    .toast {{
      position: fixed;
      bottom: 24px;
      right: 24px;
      background: var(--gray-900);
      color: white;
      padding: 14px 24px;
      border-radius: 12px;
      font-size: 14px;
      font-weight: 500;
      box-shadow: 0 8px 32px rgba(0,0,0,0.2);
      transform: translateY(100px);
      opacity: 0;
      transition: all 0.3s ease;
      z-index: 1000;
    }}
    
    .toast.show {{
      transform: translateY(0);
      opacity: 1;
    }}
    
    .toast.success {{
      background: var(--success);
    }}
    
    .toast.error {{
      background: var(--danger);
    }}
  </style>
</head>
<body>
  <div class="page">
    <header class="animate-in">
      <div class="header-title">
        <h1>🚀 AI Code Reviewer</h1>
        <p class="subtitle">Automated code analysis with AI-powered insights. Paste your code, select a language, and get instant feedback on security, performance, and best practices.</p>
      </div>
      <div class="header-badge">
        <span>🟢 Server Active</span>
        <a href="http://localhost:8000/">localhost:8000</a>
      </div>
    </header>

    <div class="panel animate-in" style="animation-delay: 0.1s;">
      <form method="post" id="reviewForm">
        <div class="grid">
          <div>
            <label for="language">📝 Programming Language</label>
            <input id="language" name="language" value="{language_value}" placeholder="e.g., python, javascript, java" list="languageOptions" />
            <datalist id="languageOptions">
              <option value="python">
              <option value="javascript">
              <option value="java">
              <option value="c++">
              <option value="c">
              <option value="go">
              <option value="ruby">
            </datalist>
          </div>
          <div>
            <label>📊 Code Quality Score</label>
            <div class="score-display">
              <div class="score-circle" style="color: {score_color};">
                {score_display}
              </div>
              <div>
                <div class="verdict-badge" style="background: {verdict_bg}; color: {verdict_text_color};">
                  ⚖️ {verdict_display}
                </div>
              </div>
            </div>
          </div>
        </div>
        <label for="code">💻 Source Code</label>
        <textarea id="code" name="code" placeholder="Paste your source code here..." spellcheck="false">{preview_code}</textarea>
        <div style="display: flex; gap: 12px; margin-top: 16px;">
          <button type="submit">
            🔍 Analyze Code
          </button>
          <button type="button" onclick="loadSample()" style="background: var(--gray-100); color: var(--gray-700);">
            📄 Load Sample
          </button>
        </div>
      </form>
    </div>

    {issues_section}
    {optimized_section}
    {json_section}
  </div>
  
  <div id="toast" class="toast"></div>

  <script>
    function switchTab(type, btn) {{
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      if (type === 'optimized') {{
        document.getElementById('codeDisplay').style.display = 'block';
        document.getElementById('codeDisplay').classList.add('active');
        document.getElementById('originalCode').style.display = 'none';
        document.getElementById('originalCode').classList.remove('active');
      }} else {{
        document.getElementById('codeDisplay').style.display = 'none';
        document.getElementById('codeDisplay').classList.remove('active');
        document.getElementById('originalCode').style.display = 'block';
        document.getElementById('originalCode').classList.add('active');
      }}
    }}
    
    function switchJsonTab(type, btn) {{
      document.querySelectorAll('.panel .tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      if (type === 'formatted') {{
        document.getElementById('jsonFormatted').style.display = 'block';
        document.getElementById('jsonFormatted').classList.add('active');
        document.getElementById('jsonRaw').style.display = 'none';
        document.getElementById('jsonRaw').classList.remove('active');
      }} else {{
        document.getElementById('jsonFormatted').style.display = 'none';
        document.getElementById('jsonFormatted').classList.remove('active');
        document.getElementById('jsonRaw').style.display = 'block';
        document.getElementById('jsonRaw').classList.add('active');
      }}
    }}
    
    function copyJson() {{
      const json = document.getElementById('jsonFormatted').textContent;
      navigator.clipboard.writeText(json).then(() => {{
        showToast('JSON copied to clipboard!', 'success');
      }}).catch(() => {{
        showToast('Failed to copy', 'error');
      }});
    }}
    
    function showToast(message, type) {{
      const toast = document.getElementById('toast');
      toast.textContent = message;
      toast.className = 'toast show ' + type;
      setTimeout(() => {{
        toast.classList.remove('show');
      }}, 3000);
    }}
    
    function loadSample() {{
      document.getElementById('language').value = 'python';
      document.getElementById('code').value = `{preview_code}`;
      document.getElementById('reviewForm').submit();
    }}
    
    // Auto-submit on first load if there's code
    document.addEventListener('DOMContentLoaded', function() {{
      const textarea = document.getElementById('code');
      if (textarea.value.trim()) {{
        // Code already loaded, no action needed
      }}
    }});
  </script>
</body>
</html>'''


class CodeReviewHandler(BaseHTTPRequestHandler):
    def _send_html(self, html):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html.encode("utf-8"))))
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def do_GET(self):
        code, language = load_default_sample()
        review = self._review_code(code, language)
        html = render_page(code, language, review)
        self._send_html(html)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        data = parse_qs(raw)
        code = data.get("code", [""])[0]
        language = data.get("language", [""])[0]

        if not code.strip():
            code, language = load_default_sample()

        review = self._review_code(code, language)
        html = render_page(code, language, review)
        self._send_html(html)

    def _review_code(self, code, language):
        language = normalize_language(language)
        if language not in SUPPORTED_LANGUAGES:
            return {
                "status": "invalid_input",
                "message": "Unsupported or missing programming language. Use python, javascript, java, c++, c, go, or ruby."
            }
        validation = validate_input(code)
        if validation.get("status") == "invalid_input":
            return validation
        code = preprocess_code(code)
        return review_code(code, language)

    def log_message(self, format, *args):
        return


def run_server():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), CodeReviewHandler)
    print(f"Server running at http://127.0.0.1:{PORT}/")
    server.serve_forever()


if __name__ == "__main__":
    run_server()
