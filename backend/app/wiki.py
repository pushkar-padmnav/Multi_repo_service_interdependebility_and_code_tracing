import re
from pathlib import Path

FM = re.compile(r"^---\n(.*?)\n---\n?", re.S)


def _title(text: str, fallback: str) -> str:
    m = FM.match(text)
    if m:
        t = re.search(r"^title:\s*(.+)$", m.group(1), re.M)
        if t: return t.group(1).strip().strip("'\"")
    h = re.search(r"^#\s+(.+)$", text, re.M)
    return h.group(1).strip() if h else fallback


OPEN_Q_FILE = re.compile(r"^open[-_ ]?questions?\.md$", re.I)
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def strip_open_questions(md: str) -> str:
    """Drop every "Open questions" section (any heading level, case-insensitive) up to the next heading of the
    same or a higher level. Fenced code blocks are left alone. The files on disk are not changed."""
    out, skip_level, fence = [], 0, False
    for line in md.splitlines(keepends=True):
        if line.lstrip().startswith(("```", "~~~")):
            fence = not fence
        m = None if fence else HEADING.match(line.rstrip("\n"))
        if m:
            level = len(m.group(1))
            if skip_level and level <= skip_level: skip_level = 0
            if not skip_level and re.fullmatch(r"open questions?(\s*\(.*\))?:?", m.group(2).strip().strip("*_"), re.I):
                skip_level = level
        if not skip_level: out.append(line)
    return "".join(out)


def tree(root: Path) -> list:
    """Nested folders/pages under an openwiki/ folder, index.md first."""
    def walk(d: Path, rel: str):
        out = []
        files = sorted([p for p in d.iterdir() if p.is_file() and p.suffix == ".md" and not p.name.startswith(".")],
                       key=lambda p: (p.name != "index.md", p.name != "quickstart.md", p.name))
        for f in files:
            if f.name.upper() == "INSTRUCTIONS.MD" or OPEN_Q_FILE.match(f.name): continue
            text = f.read_text(errors="replace")
            title = "Overview" if (f.name == "index.md" and rel) else _title(text, f.stem)
            out.append({"type": "page", "path": f"{rel}{f.name}", "title": title})
        for sub in sorted(p for p in d.iterdir() if p.is_dir() and not p.name.startswith(".")):
            children = walk(sub, f"{rel}{sub.name}/")
            if children:
                out.append({"type": "folder", "path": f"{rel}{sub.name}/", "title": sub.name, "children": children})
        return out
    return walk(root, "") if root.is_dir() else []


def page(root: Path, rel: str) -> dict:
    rel = rel.lstrip("/")
    if rel.startswith("openwiki/"): rel = rel[len("openwiki/"):]
    p = (root / rel).resolve()
    if root.resolve() not in p.parents and p != root.resolve():
        raise ValueError("bad path")
    if p.is_dir(): p = p / "index.md"
    if not p.exists() or p.suffix != ".md" or OPEN_Q_FILE.match(p.name):
        raise FileNotFoundError(rel)
    text = p.read_text(errors="replace")
    body = strip_open_questions(FM.sub("", text, count=1))
    return {"path": str(p.relative_to(root.resolve())).replace("\\", "/"), "title": _title(text, p.stem), "markdown": body}
