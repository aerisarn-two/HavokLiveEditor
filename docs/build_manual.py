"""Render the English manual; link to the same revision as the downloaded plugin."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from markdown_it import MarkdownIt
from weasyprint import HTML

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
OUTPUT = ROOT / "dist/HavokLiveEditor-Manual-EN.pdf"


def main():
    repo = os.environ.get("GITHUB_REPOSITORY", "aerisarn-two/HavokLiveEditor")
    revision = os.environ.get("GITHUB_SHA", "main")
    md = MarkdownIt("commonmark").enable("table")
    tokens = md.parse((DOCS / "manual.md").read_text(encoding="utf-8"))
    for block in tokens:
        for token in block.children or ():
            if token.type not in ("link_open", "image"):
                continue
            url = urlsplit(token.attrGet("href" if token.type == "link_open" else "src"))
            if url.scheme or not url.path:
                continue
            source = (DOCS / url.path).resolve(strict=True).relative_to(ROOT)
            if token.type == "link_open":
                link = f"https://github.com/{repo}/blob/{revision}/{source.as_posix()}"
                token.attrSet("href", link + ("#" + url.fragment if url.fragment else ""))
    body = md.renderer.render(tokens, md.options, {})
    html = (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<title>Havok Live Editor · English manual</title>'
        f'<body>{body}</body></html>'
    )
    OUTPUT.parent.mkdir(exist_ok=True)
    HTML(string=html, base_url=DOCS.as_uri() + "/").write_pdf(OUTPUT, stylesheets=[str(DOCS / "print.css")])
    print(OUTPUT)


if __name__ == "__main__":
    main()
