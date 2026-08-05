#!/usr/bin/env python3
"""
简历构建脚本 — 数据驱动单页 A4 PDF/TXT/PNG

工作流:
  data/*.yaml          (模块化内容,本地编辑)
        ↓
  HTML 渲染            (本脚本)
        ↓
  Chrome --headless    (--print-to-pdf)
        ↓
  PDF 文本层修复       (fix_pdf_text.py)
        ↓
  out/                 (resume.{pdf,txt,png})

用法:
    python3 build.py

模块化文件:
    data/profile.yaml              # 姓名 / tagline / 联系方式 / 头像
    data/education.yaml            # 教育经历
    data/experience/_company.yaml  # 公司行
    data/experience/01-*.yaml      # N 个工作子模块(按文件名排序)
    data/internships.yaml          # 实习经历
    data/ai_practice.yaml          # AI / 项目经历
    data/summary.yaml              # 个人总结
    styles.css                     # 样式
    avatar.png                     # 头像图片

编辑任一 yaml 后,跑本脚本即重新出成品,排版不变。
"""
from __future__ import annotations

import html as _html
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import yaml

BUILD_DIR = Path(__file__).resolve().parent
DATA_DIR = BUILD_DIR / "data"
OUTPUT_DIR = BUILD_DIR / "out"
FIX_SCRIPT = BUILD_DIR / "fix_pdf_text.py"

OUT_BASENAME = "resume"
PREVIEW_NAME = "resume-preview.png"


def _find_chrome() -> str:
    """跨平台查找 Chrome / Chromium 可执行文件路径"""
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    candidates_by_platform = {
        "darwin": [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ],
        "win32": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
        "linux": [],
    }
    for p in candidates_by_platform.get(sys.platform, []):
        if Path(p).exists():
            return p
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    raise RuntimeError(
        "找不到 Chrome / Chromium / Edge。请设置环境变量 CHROME_PATH,"
        "或安装 Google Chrome (https://www.google.com/chrome/)。"
    )


CHROME = None  # 延迟到 main 里查找,避免 import 时报错


# ===========================================================
# YAML 加载
# ===========================================================

def load_yaml(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_data() -> dict:
    profile = load_yaml(DATA_DIR / "profile.yaml")
    education = load_yaml(DATA_DIR / "education.yaml")
    company = load_yaml(DATA_DIR / "experience" / "_company.yaml")
    work_modules = sorted(
        (DATA_DIR / "experience").glob("[!_]*.yaml"),  # 跳过下划线开头
        key=lambda p: p.name,
    )
    experience_modules = [load_yaml(p) for p in work_modules]
    internships = load_yaml(DATA_DIR / "internships.yaml")
    ai_practice = load_yaml(DATA_DIR / "ai_practice.yaml")
    summary = load_yaml(DATA_DIR / "summary.yaml")
    return {
        "profile": profile,
        "education": education,
        "experience_company": company,
        "experience_modules": experience_modules,
        "internships": internships,
        "ai_practice": ai_practice,
        "summary": summary,
    }


# ===========================================================
# 文本处理
# ===========================================================

BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def _bold(text: str) -> str:
    """**xxx** → <b>xxx</b>"""
    return BOLD_RE.sub(r"<b>\1</b>", text)


def _escape(text: str) -> str:
    """转义除已写好的 HTML 标签外的字符;允许 **bold** 和 &nbsp; / & 实体"""
    PLACE = "\x00NBSP\x00"
    text = text.replace("&nbsp;", PLACE)
    text = _html.escape(text, quote=False)
    text = text.replace(PLACE, "&nbsp;")
    return text


def _rich(text: str) -> str:
    """普通文本 + **bold** → 安全 HTML"""
    return _bold(_escape(text))


# ===========================================================
# HTML 渲染(各 section)
# ===========================================================

def render_hero(profile: dict) -> str:
    contact_items = "\n        ".join(
        f"<span><b>{_escape(c['label'])}</b> {_escape(c['value'])}</span>"
        for c in profile.get("contact", [])
    )
    return f"""  <header class="hero">
    <div class="hero-left">
      <h1>{_escape(profile['name'])}</h1>
      <div class="tagline">{_escape(profile['tagline'])}</div>
      <div class="contact">
        {contact_items}
      </div>
    </div>
    <div class="hero-right">
      <img src="{_escape(profile.get('avatar', 'avatar.png'))}" alt="avatar">
    </div>
  </header>"""


def render_section_title(zh: str, en: str = "") -> str:
    en_html = f'<span class="en">{_escape(en)}</span>' if en else ""
    return f"""    <div class="section-title">
      <h2>{_escape(zh)}</h2>{en_html}
    </div>
    <div class="section-rule"></div>"""


def render_education(edu: dict) -> str:
    rows = []
    for s in edu.get("schools", []):
        rows.append(
            f"""    <div class="edu-row">
      <span class="sch">{_escape(s['name'])}</span>
      <span class="maj">{_escape(s['major'])}</span>
      <span class="deg">{_escape(s['degree'])}</span>
      <span class="when">{_escape(s['when'])}</span>
    </div>"""
        )
    honor = edu.get("honor", "").strip()
    honor_html = f'    <div class="honor">{_rich(honor)}</div>' if honor else ""
    body = "\n".join(rows) + ("\n" + honor_html if honor_html else "")
    return f"""  <section>
{render_section_title('教育经历')}

{body}
  </section>"""


def _bullet_html(b) -> str:
    if isinstance(b, str):  # 纯字符串 bullet(实习段常用)
        return f"      <li>{_rich(b)}</li>"
    label = b.get("label", "").strip()
    note = b.get("note", "").strip()
    text = b.get("text", "").strip()
    parts = []
    if label:
        parts.append(f"<b>{_rich(label)}</b>")
    if note:
        parts.append(_rich(note))
    head = "".join(parts)
    if head and text:
        return f"      <li>{head}:{_rich(text)}</li>"
    if head:
        return f"      <li>{head}</li>"
    return f"      <li>{_rich(text)}</li>"


def render_experience(company: dict, modules: list[dict]) -> str:
    org = f"""    <div class="org">
      <span class="name">{_escape(company['company'])}</span>
      <span class="meta">{company['meta']}</span>
    </div>"""
    blocks = [org]
    for mod in modules:
        bullets = "\n".join(_bullet_html(b) for b in mod.get("bullets", []))
        blocks.append(
            f"""    <div class="sub">{_escape(mod['sub_title'])}</div>
    <ul>
{bullets}
    </ul>"""
        )
    body = "\n\n".join(blocks)
    return f"""  <section>
{render_section_title('工作经历')}

{body}
  </section>"""


def render_internships(intern: dict) -> str:
    blocks = []
    for c in intern.get("companies", []):
        bullets = "\n".join(_bullet_html(b) for b in c.get("bullets", []))
        blocks.append(
            f"""    <div class="org">
      <span class="name">{_escape(c['name'])}</span>
      <span class="meta">{c['meta']}</span>
    </div>
    <ul>
{bullets}
    </ul>"""
        )
    body = "\n\n".join(blocks)
    return f"""  <section>
{render_section_title('实习经历')}

{body}
  </section>"""


def render_ai_practice(ai: dict) -> str:
    bullets = "\n".join(_bullet_html(b) for b in ai.get("bullets", []))
    return f"""  <section>
{render_section_title(ai.get('section_title', '游戏经历与 AI 实操'))}
    <ul class="ai-list">
{bullets}
    </ul>
  </section>"""


def render_summary(summary: dict) -> str:
    return f"""  <section class="summary-section">
{render_section_title('个人总结')}
    <div class="summary">
      {_rich(summary['text'].strip())}
    </div>
  </section>"""


# ===========================================================
# 主模板
# ===========================================================

def render_html(data: dict) -> str:
    styles = (BUILD_DIR / "styles.css").read_text(encoding="utf-8")
    parts = [
        render_hero(data["profile"]),
        render_education(data["education"]),
        render_experience(data["experience_company"], data["experience_modules"]),
        render_internships(data["internships"]),
        render_ai_practice(data["ai_practice"]),
        render_summary(data["summary"]),
    ]
    body = "\n\n".join(parts)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{_escape(data['profile']['name'])} · 个人简历</title>
<style>
{styles}
</style>
</head>
<body>
<div class="page">

{body}

</div>
</body>
</html>
"""


# ===========================================================
# Chrome → PDF + 文本层修复 + 副本
# ===========================================================

def chrome_print_pdf(html_path: Path, pdf_path: Path) -> None:
    subprocess.run(
        [
            CHROME,
            "--headless",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            f"file://{html_path}",
        ],
        check=True,
        capture_output=True,
    )


def fix_pdf_text(in_pdf: Path, out_pdf: Path) -> None:
    subprocess.run(
        [sys.executable, str(FIX_SCRIPT), str(in_pdf), str(out_pdf)],
        check=True,
    )


def generate_txt(pdf_path: Path, txt_path: Path) -> None:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    text = "\n".join(p.extract_text() for p in reader.pages)
    text = unicodedata.normalize("NFKC", text)
    # 繁→简兜底(Chrome 在 macOS 上偶发把 PingFang 简体字推断为繁体)
    fallback = {"門": "门", "長": "长", "頁": "页", "見": "见", "飛": "飞", "車": "车", "魚": "鱼"}
    for trad, simp in fallback.items():
        text = text.replace(trad, simp)
    txt_path.write_text(text, encoding="utf-8")


def generate_preview(pdf_path: Path, png_path: Path) -> bool:
    """将 PDF 首页渲染为 PNG。macOS 用 sips;其他平台用 pdftoppm 或 pypdfium2。失败返回 False。"""
    # ① macOS
    if sys.platform == "darwin" and shutil.which("sips"):
        subprocess.run(
            ["sips", "-s", "format", "png", "-s", "dpiHeight", "200",
             "-s", "dpiWidth", "200", str(pdf_path), "--out", str(png_path)],
            check=True, capture_output=True,
        )
        return True
    # ② Linux/其他 - pdftoppm
    if shutil.which("pdftoppm"):
        tmp_prefix = png_path.with_suffix("")
        subprocess.run(
            ["pdftoppm", "-png", "-r", "200", "-f", "1", "-l", "1",
             str(pdf_path), str(tmp_prefix)],
            check=True, capture_output=True,
        )
        # pdftoppm 输出的是 <prefix>-1.png,重命名
        produced = tmp_prefix.parent / f"{tmp_prefix.name}-1.png"
        if produced.exists():
            produced.rename(png_path)
            return True
    # ③ 兜底 - pypdfium2 (可选依赖)
    try:
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(str(pdf_path))
        image = pdf[0].render(scale=2.8).to_pil()
        image.save(str(png_path))
        return True
    except Exception:
        pass
    return False


# ===========================================================
# main
# ===========================================================

def main() -> None:
    global CHROME
    CHROME = _find_chrome()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("📋 1/5  读取 yaml 数据...")
    data = load_data()

    print("🖨️  2/5  渲染 HTML...")
    html = render_html(data)
    html_path = BUILD_DIR / "resume.html"
    html_path.write_text(html, encoding="utf-8")

    print("🌐 3/5  Chrome headless → PDF...")
    raw_pdf = BUILD_DIR / "resume.pdf"
    chrome_print_pdf(html_path, raw_pdf)

    print("🔧 4/5  修复 PDF 文本层(CJK 兼容字形)...")
    final_pdf = OUTPUT_DIR / f"{OUT_BASENAME}.pdf"
    fix_pdf_text(raw_pdf, final_pdf)

    print("📝 5/5  生成 ATS-friendly .txt + 预览 .png...")
    txt_path = OUTPUT_DIR / f"{OUT_BASENAME}.txt"
    png_path = OUTPUT_DIR / PREVIEW_NAME
    generate_txt(final_pdf, txt_path)
    preview_ok = generate_preview(final_pdf, png_path)

    print()
    print("✅ 构建完成:")
    print(f"   PDF:    {final_pdf}")
    print(f"   TXT:    {txt_path}")
    if preview_ok:
        print(f"   预览:    {png_path}")
    else:
        print("   预览:    (未生成,系统缺少 sips / pdftoppm / pypdfium2)")


if __name__ == "__main__":
    main()
