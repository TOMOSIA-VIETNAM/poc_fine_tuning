"""Xuất các báo cáo reports/step-*.md thành PDF tự chứa để chia sẻ (Teams, email).

Sơ đồ Mermaid được vẽ thành PNG bằng mermaid-cli; ảnh biểu đồ được nhúng thẳng vào trang; in PDF bằng Chrome headless.
Input : reports/step-*.md, reports/figures/*.png
Output: reports/pdf/step-*.pdf

Cần: Node (npx tải @mermaid-js/mermaid-cli lần đầu), Google Chrome.
Chạy: uv run --with markdown-it-py python -m poc.export_reports
"""
import base64
import re
import subprocess
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
MMDC = ["npx", "-y", "@mermaid-js/mermaid-cli@11"]

CSS = """
@page { size: A4; margin: 16mm 14mm; }
body { font-family: "Helvetica Neue", Arial, sans-serif; font-size: 10.5pt; line-height: 1.5; color: #1f2328; }
h1 { font-size: 18pt; border-bottom: 2px solid #d0d7de; padding-bottom: 4px; }
h2 { font-size: 14pt; border-bottom: 1px solid #d0d7de; padding-bottom: 3px; margin-top: 22px; }
h3 { font-size: 12pt; margin-top: 16px; }
table { border-collapse: collapse; margin: 8px 0; font-size: 9.5pt; }
th, td { border: 1px solid #d0d7de; padding: 4px 8px; vertical-align: top; }
th { background: #f6f8fa; }
tr, img, pre { page-break-inside: avoid; }
img { max-width: 100%; display: block; margin: 8px auto; }
code { font-family: Menlo, monospace; font-size: 9pt; background: #f6f8fa; padding: 1px 3px; border-radius: 3px; }
pre { background: #f6f8fa; padding: 8px 10px; border-radius: 4px; white-space: pre-wrap; overflow-wrap: anywhere; }
pre code { padding: 0; background: none; font-size: 8.5pt; }
blockquote { margin: 8px 0; padding: 4px 12px; border-left: 4px solid #d0d7de; color: #57606a; }
"""


def render_mermaid(md_text: str, work: Path) -> str:
    """Thay mỗi khối ```mermaid bằng ảnh PNG do mermaid-cli vẽ; trả về markdown mới.
    Lưu ý: mermaid-cli ghi ảnh cạnh file output với tên <tên>-1.png, <tên>-2.png…"""
    if "```mermaid" not in md_text:
        return md_text
    src, out = work / "in.md", work / "out.md"
    src.write_text(md_text, encoding="utf-8")
    subprocess.run(MMDC + ["-i", str(src), "-o", str(out), "-e", "png", "-s", "2", "-q"], check=True)
    return out.read_text(encoding="utf-8")


def embed_images(html: str, base_dirs: list[Path]) -> str:
    """Đổi mọi <img src="đường dẫn tương đối"> thành data URI base64 để file HTML/PDF không phụ thuộc ảnh bên ngoài."""
    def repl(m):
        """Tìm ảnh trong các thư mục gốc theo thứ tự; không thấy thì để nguyên để dễ phát hiện."""
        rel = m.group(1)
        for d in base_dirs:
            p = (d / rel).resolve()
            if p.exists():
                return f'src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}"'
        print(f"  ! không tìm thấy ảnh: {rel}")
        return m.group(0)
    return re.sub(r'src="(?!data:|https?:)([^"]+)"', repl, html)


def export(md_path: Path, out_dir: Path) -> Path:
    """Một báo cáo .md → một file .pdf trong `out_dir`."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        md_text = render_mermaid(md_path.read_text(encoding="utf-8"), work)
        # CommonMark (không phải python-markdown) vì báo cáo hay viết danh sách ngay sau đoạn văn, không có dòng trống.
        body = MarkdownIt("commonmark").enable("table").render(md_text)
        body = embed_images(body, [md_path.parent, work])
        title = md_text.splitlines()[0].lstrip("# ").strip()
        html_path = work / "page.html"
        html_path.write_text(f'<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>{title}</title>'
                             f"<style>{CSS}</style></head><body>{body}</body></html>", encoding="utf-8")
        pdf = out_dir / f"{md_path.stem}.pdf"
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", html_path.as_uri()], check=True, capture_output=True)
    return pdf


def main() -> None:
    """Xuất toàn bộ reports/step-*.md ra reports/pdf/."""
    out_dir = REPORTS / "pdf"
    out_dir.mkdir(exist_ok=True)
    for md in sorted(REPORTS.glob("step-*.md")):
        print(f"→ {export(md, out_dir).relative_to(ROOT)}")


if __name__ == "__main__":
    main()
