"""The small part of Markdown that drafts use, read once for both make_docx.py and make_print.py. Not a command: import it."""
import re

_INLINE = re.compile(r"\*\*(.+?)\*\*|(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)|\[([^\]]+)\]\(((?:https?://|mailto:)[^)\s]+)\)|<((?:https?://|mailto:)[^>\s]+)>")
_DATED = re.compile(r"\b(?:19|20)\d\d\b|present|current|today|ongoing", re.I)


def inline(text):
    """[(style, text, link)] with style "", "b" or "i"."""
    out, at = [], 0
    for m in _INLINE.finditer(text):
        if m.start() > at:
            out.append(("", text[at:m.start()], ""))
        bold, italic, label, link, bare = m.groups()
        out.append(("b", bold, "") if bold else ("i", italic, "") if italic else ("", label or bare.replace("mailto:", ""), link or bare))
        at = m.end()
    return out + ([("", text[at:], "")] if at < len(text) else [])


def _deliberate(line, following):
    """Was this line ended on purpose (an address, a signature), or only wrapped by an editor?"""
    return line.endswith(("  ", "\\")) or len(line.rstrip()) + len(following.split(" ")[0]) < 60


def blocks(text):
    """[(kind, content)]: h1 h2 h3 p (list of lines), li (level, text), ol (number, text), row (left, right), table (rows).
    Quoted lines (>) are notes to the candidate and are left out."""
    out, para = [], []

    def flush():
        if para:
            lines = [para[0].rstrip("\\").strip()]
            for before, line in zip(para, para[1:]):
                if _deliberate(before, line):
                    lines.append(line.rstrip("\\").strip())
                else:
                    lines[-1] += " " + line.strip()
            out.append(("p", lines))
            para.clear()

    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    for raw in text.splitlines():
        line = raw.strip()
        head = re.match(r"(#{1,3})\s+(.*)", line)
        item = re.match(r"(\s*)[-*•]\s+(.*)", raw)
        number = re.match(r"(\d{1,2})[.)]\s+(.*)", line)
        if not line or line.startswith(">") or re.fullmatch(r"([-*_])\1{2,}", line):
            flush()
        elif head:
            flush()
            out.append((f"h{len(head.group(1))}", head.group(2).strip()))
        elif line.startswith("|") and line.count("|") > 2:
            flush()
            cells = [c.strip() for c in line.strip("|").split("|")]
            if out and out[-1][0] == "table":
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    out[-1][1].append(cells)
            else:
                out.append(("table", [cells]))
        elif item:
            flush()
            out.append(("li", (min(len(item.group(1)) // 2, 1), item.group(2))))
        elif number:
            flush()
            out.append(("ol", (int(number.group(1)), number.group(2))))
        elif line.count(" | ") == 1 and len(line) < 140 and _DATED.search(line.split(" | ")[1]):
            flush()
            out.append(("row", tuple(part.strip() for part in line.split(" | "))))
        elif raw.startswith("  ") and out and out[-1][0] in ("li", "ol") and not para:
            kind, (n, before) = out[-1]
            out[-1] = (kind, (n, f"{before} {line}"))  # a wrapped list item
        else:
            para.append(raw)
    flush()
    return out


def words(text):
    """Word count of what the reader sees."""
    flat = []
    for kind, content in blocks(text):
        flat += [content] if isinstance(content, str) else content if kind == "p" else [content[1]] if kind in ("li", "ol") else \
            list(content) if kind == "row" else [c for row in content for c in row]
    return len(re.findall(r"[^\W_]+(?:['’.-][^\W_]+)*", " ".join("".join(t for _, t, _ in inline(f)) for f in flat)))
