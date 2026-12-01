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


def tree(root: Path) -> list:
    """Nested folders/pages under an openwiki/ folder, index.md first."""
    def walk(d: Path, rel: str):
        out = []
        files = sorted([p for p in d.iterdir() if p.is_file() and p.suffix == ".md" and not p.name.startswith(".")],
                       key=lambda p: (p.name != "index.md", p.name != "quickstart.md", p.name))
        for f in files:
            if f.name.upper() == "INSTRUCTIONS.MD": continue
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
    if not p.exists() or p.suffix != ".md":
        raise FileNotFoundError(rel)
    text = p.read_text(errors="replace")
    body = FM.sub("", text, count=1)
    return {"path": str(p.relative_to(root.resolve())).replace("\\", "/"), "title": _title(text, p.stem), "markdown": body}
