"""Private-work guard: consumer paths, stand-in names and word shingles.

Design: docs/designs/private-work-guard.md, Part 1. The check reads the operational
database and consumer item bytes; it never writes a database and never calls
`inventory.scan`. Callers in `cli.py` refuse `SYNC` paths before entering this module.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from pathlib import Path

from chanchi import db, inventory, projects
from chanchi.errors import ChanchiError

N = 8
FIX = "move the content to SYNC/"
_PROSE = frozenset({".md", ".mdc", ".mdx", ".txt"})
_ALLOWLIST = ("skills", "agents", "src", "README.md", "FEATURE_MAP.md")
_DETAILS = {
    "item_path": "item_path matches a consumer item",
    "stand_in_name": "stand_in_name matches a placeholder",
    "fingerprint": "sequence matches a consumer item",
}
_CORPUS_EMPTY = {"code": "corpus_empty", "reason": "no consumer items are available"}
_PROJECT_MISSING = {"code": "project_missing", "reason": "a registered project folder is missing"}
_EXEMPT = frozenset({
    "src/chanchi/privacy.py",
    "tests/test_privacy.py",
    "tests/test_privacy_check.py",
    "docs/designs/private-work-guard.md",
})
_STAND_INS = (
    "proyecto consumidor a",
    "proyecto consumidor b",
    "proyecto consumidor c",
    "consumer project a",
    "consumer project b",
    "proyecto a",
    "proyecto b",
    "proyecto c",
    "project a",
    "project b",
    "project c",
    "project-a",
    "project-b",
    "project-c",
    "project_a",
    "project_b",
    "project_c",
)
_STAND_IN = re.compile(
    r"\b(?:" + "|".join(re.escape(pattern) for pattern in _STAND_INS) + r")\b",
    re.IGNORECASE,
)
_FENCE = re.compile(r"^(?:`{3,}|~{3,})")
_TOKEN = re.compile(r"(?:[\w.+@-]+/)+[\w.+@-]+")
_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_ATX = re.compile(r"^[ ]{0,3}#{1,6}(?= |$)")
# `git -c` belongs before the subcommand. `_git` already inserts `core.quotepath`.
_DIFF_CONFIG = ("-c", "diff.mnemonicPrefix=false", "-c", "diff.noprefix=false")


class _Item:
    def __init__(self, path: str, directory: bool, roots: tuple[str, ...]) -> None:
        self.path = path
        self.directory = directory
        self.roots = roots


def check(
    cwd: Path | None = None,
    *,
    mode: str,
    paths: list[str] | None = None,
    text: str | None = None,
    label: str | None = None,
) -> dict:
    """Scan one input mode. `findings` is empty when nothing matched."""
    top = projects.git_toplevel(cwd)
    if top is None:
        raise ChanchiError(
            "project_not_detected",
            "the current directory is not inside a git repository",
            field="project",
            hint="run from the project's repository",
        )
    active, shingles, items, warnings = _corpus(top)
    if mode == "staged":
        findings = _scan_staged(top, active, shingles, items)
    elif mode == "tracked":
        findings = _scan_tracked(top, active, shingles, items)
    elif mode == "path":
        findings = _scan_paths(top, paths or [], active, shingles, items)
    elif mode == "text":
        findings = _scan_text(
            label or "(stdin)", text or "", active, shingles, items, added=None, fingerprint=True
        )
    else:
        raise ChanchiError("internal", f"unknown privacy mode: {mode}")
    return {"findings": findings, "counts": _counts(findings), "scan_warnings": warnings}


# --- corpus -----------------------------------------------------------------------


def _open_readonly(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA query_only = ON")
    return conn


def _corpus(top: Path) -> tuple[bool, set[str], list[_Item], list[dict]]:
    here = projects.main_worktree(top)
    covered: set[Path] = set()
    if here is not None:
        covered.add(here)
    path = db.operational_path()
    if path.is_file():
        conn = _open_readonly(path)
        try:
            active, shingles, items, warnings = _load_corpus(conn, top)
            covered.update(_registered_locator_dirs(conn))
        finally:
            conn.close()
    else:
        active, shingles, items, warnings = False, set(), [], [dict(_CORPUS_EMPTY)]
    ref_shingles, ref_items = _reference_corpus(top, here, covered)
    if ref_items:
        warnings = [item for item in warnings if item.get("code") != "corpus_empty"]
        shingles.update(ref_shingles)
        items.extend(ref_items)
        active = True
    if not active:
        if not any(item.get("code") == "corpus_empty" for item in warnings):
            warnings.append(dict(_CORPUS_EMPTY))
        return False, set(), [], warnings
    return True, shingles, items, warnings


def _registered_locator_dirs(conn: sqlite3.Connection) -> set[Path]:
    found: set[Path] = set()
    rows = conn.execute(
        "SELECT l.value AS value FROM project_locators l "
        "JOIN projects p ON p.id = l.project_id "
        "WHERE l.kind = 'path' AND p.registered_at IS NOT NULL "
        "AND EXISTS (SELECT 1 FROM project_items i WHERE i.project_id = p.id)"
    )
    for row in rows:
        try:
            candidate = Path(row["value"]).resolve()
        except OSError:
            continue
        if candidate.is_dir():
            found.add(candidate)
    return found


def _reference_corpus(
    top: Path, here: Path | None, covered: set[Path]
) -> tuple[set[str], list[_Item]]:
    """Items from direct `external-references` symlinks on the main worktree.

    Read-only. A dangling link, a link to a file, the repository under test, and a
    target of a registered project that has at least one project_items row are skipped.
    Nothing is written.
    """
    if here is None:
        return set(), []
    folder = here / "external-references"
    try:
        if not folder.is_dir():
            return set(), []
        entries = sorted(folder.iterdir(), key=lambda entry: entry.name)
    except OSError:
        return set(), []
    allow = _allowlist(top)
    shingles: set[str] = set()
    items: list[_Item] = []
    for entry in entries:
        target = _reference_target(entry, here, covered)
        if target is None:
            continue
        covered.add(target)
        found, _skipped = inventory.walk(target, list(inventory.DEFAULT_ROOTS))
        for item in found:
            rel = item["path"]
            items.append(_Item(rel, _is_directory(target, rel), inventory.DEFAULT_ROOTS))
            for file, blob in _read_item(target / rel):
                if not _is_prose(file):
                    continue
                for phrase, _lines in _shingles(blob):
                    if phrase not in allow:
                        shingles.add(phrase)
    return shingles, items


def _reference_target(entry: Path, here: Path, covered: set[Path]) -> Path | None:
    try:
        if not entry.is_symlink():
            return None
        target = entry.resolve(strict=True)
    except OSError:
        return None
    if not target.is_dir() or target in covered:
        return None
    if projects.main_worktree(target) == here:
        return None
    return target


def _load_corpus(conn: sqlite3.Connection, top: Path) -> tuple[bool, set[str], list[_Item], list[dict]]:
    warnings: list[dict] = []
    here = projects.main_worktree(top)
    allow = _allowlist(top)
    shingles: set[str] = set()
    items: list[_Item] = []
    consumer_rows = 0
    registered = conn.execute("SELECT id FROM projects WHERE registered_at IS NOT NULL")
    for project in registered:
        pid = project["id"]
        locators = [
            row["value"]
            for row in conn.execute(
                "SELECT value FROM project_locators WHERE project_id = ? AND kind = 'path' ORDER BY id",
                (pid,),
            )
        ]
        if here is not None and any(_same_worktree(value, here) for value in locators):
            continue
        rows = conn.execute("SELECT path FROM project_items WHERE project_id = ?", (pid,)).fetchall()
        if not rows:
            continue
        consumer_rows += len(rows)
        root = inventory.project_root(conn, pid)
        if root is None:
            warnings.append(dict(_PROJECT_MISSING))
        roots = tuple(dict.fromkeys((*inventory.DEFAULT_ROOTS, *inventory.item_dirs(conn, pid))))
        for row in rows:
            rel = row["path"]
            items.append(_Item(rel, _is_directory(root, rel), roots))
            if root is None:
                continue
            for file, blob in _read_item(root / rel):
                if not _is_prose(file):
                    continue
                for phrase, _lines in _shingles(blob):
                    if phrase not in allow:
                        shingles.add(phrase)
    if consumer_rows == 0:
        warnings.append(dict(_CORPUS_EMPTY))
        return False, set(), [], warnings
    return True, shingles, items, warnings


def _same_worktree(locator: str, here: Path) -> bool:
    return projects.main_worktree(Path(locator)) == here


def _is_directory(root: Path | None, rel: str) -> bool:
    if root is not None:
        candidate = root / rel
        try:
            if candidate.is_symlink():
                return False
            if candidate.exists():
                return candidate.is_dir()
        except OSError:
            return False
    return not rel.endswith(".md")


def _is_prose(path: Path | str) -> bool:
    return Path(path).suffix.lower() in _PROSE


def _read_item(path: Path):
    """UTF-8 text of a file item, or of every regular file under a directory item."""
    try:
        if path.is_symlink():
            return
        if path.is_file():
            text = _read_utf8(path)
            if text is not None:
                yield path, text
            return
        if not path.is_dir():
            return
    except OSError:
        return
    for dirpath, dirnames, filenames in os.walk(path, followlinks=False):
        kept = []
        for name in dirnames:
            child = Path(dirpath) / name
            if not child.is_symlink():
                kept.append(name)
        dirnames[:] = kept
        for name in filenames:
            file = Path(dirpath) / name
            if file.is_symlink():
                continue
            text = _read_utf8(file)
            if text is not None:
                yield file, text


def _read_utf8(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _allowlist(top: Path) -> set[str]:
    listed = _git(top, "ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *_ALLOWLIST)
    if not listed:
        return set()
    phrases: set[str] = set()
    for name in listed.split("\0"):
        if not name:
            continue
        blob = _git(top, "cat-file", "-p", f"HEAD:{name}", text=False)
        if blob is None:
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            continue
        phrases.update(phrase for phrase, _lines in _shingles(text))
    return phrases


# --- inputs -----------------------------------------------------------------------


def _scan_staged(top: Path, active: bool, shingles: set[str], items: list[_Item]) -> list[dict]:
    raw = _git(top, *_DIFF_CONFIG, "diff", "--cached", "--raw", "-z", "--no-ext-diff", "--no-color") or ""
    entries = _parse_raw(raw)
    patch = _git(top, *_DIFF_CONFIG, "diff", "--cached", "-U0", "--no-color", "--no-ext-diff") or ""
    added = _added_lines(patch, entries)
    findings: list[dict] = []
    for entry in entries:
        if entry["status"].startswith("D") or entry["mode"] == "160000":
            continue
        path = entry["path"]
        fresh = entry["status"][:1] in "ARC" or entry["mode"] == "120000"
        if active:
            findings.extend(_path_hits(path, path, items))
        if fresh:
            findings.extend(_stand_in_text(path, path))
        blob = _git(top, "cat-file", "-p", f":{path}", text=False)
        if blob is None:
            continue
        if entry["mode"] == "120000":
            target = blob.decode("utf-8", "surrogateescape").split("\0", 1)[0].rstrip("\n")
            if active:
                findings.extend(_path_hits(path, target, items))
            findings.extend(_stand_in_text(path, target))
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            continue
        findings.extend(
            _scan_text(path, text, active, shingles, items, added.get(path), fingerprint=_is_prose(path))
        )
    return findings


def _scan_tracked(top: Path, active: bool, shingles: set[str], items: list[_Item]) -> list[dict]:
    if not active:
        return []
    listed = _git(top, "ls-tree", "-r", "-z", "HEAD") or ""
    findings: list[dict] = []
    for entry in listed.split("\0"):
        if "\t" not in entry:
            continue
        meta, path = entry.split("\t", 1)
        mode = meta.split(" ", 1)[0]
        if mode == "160000":
            continue
        if active:
            findings.extend(_path_hits(path, path, items))
        blob = _git(top, "cat-file", "-p", f"HEAD:{path}", text=False)
        if blob is None:
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            continue
        findings.extend(_item_paths(path, text, items))
        if _is_prose(path):
            findings.extend(_fingerprints(path, text, shingles, None))
    return findings


def _scan_paths(
    top: Path, paths: list[str], active: bool, shingles: set[str], items: list[_Item]
) -> list[dict]:
    findings: list[dict] = []
    for raw in paths:
        rel = _inside(top, raw)
        file = top / rel
        try:
            data = file.read_bytes()
        except OSError as exc:
            raise ChanchiError(
                "invalid_value", "path is not readable", field="path", hint="pass a regular file"
            ) from exc
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        findings.extend(_scan_text(rel, text, active, shingles, items, None, fingerprint=_is_prose(rel)))
    return findings


def _scan_text(
    file: str,
    text: str,
    active: bool,
    shingles: set[str],
    items: list[_Item],
    added: set[int] | None,
    *,
    fingerprint: bool,
) -> list[dict]:
    findings: list[dict] = []
    if active:
        findings.extend(_item_paths(file, text, items))
        if fingerprint:
            findings.extend(_fingerprints(file, text, shingles, added))
    findings.extend(_stand_in_lines(file, text, added))
    return findings


def _inside(top: Path, raw: str) -> str:
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = top / candidate
    if candidate.is_symlink() or not candidate.is_file():
        raise ChanchiError(
            "invalid_value",
            "path is not a file in the repository",
            field="path",
            hint="pass a regular file inside the git repository",
        )
    try:
        rel = candidate.resolve().relative_to(top.resolve())
    except ValueError:
        raise ChanchiError(
            "invalid_value",
            "path is outside the repository",
            field="path",
            hint="pass a file inside the git repository",
        ) from None
    return rel.as_posix()


# --- rules ------------------------------------------------------------------------


def _path_hits(file: str, token: str, items: list[_Item]) -> list[dict]:
    cleaned = _clean_token(token)
    if cleaned is None:
        return []
    for item in items:
        if _matches(cleaned, item):
            return [_finding(file, 1, "item_path")]
    return []


def _item_paths(file: str, text: str, items: list[_Item]) -> list[dict]:
    found = []
    seen: set[tuple[str, int]] = set()
    for lineno, token in _tokens(text):
        for item in items:
            if not _matches(token, item):
                continue
            if (token, lineno) in seen:
                break
            seen.add((token, lineno))
            found.append(_finding(file, lineno, "item_path"))
            break
    return found


def _matches(token: str, item: _Item) -> bool:
    if not any(token == root or token.startswith(root + "/") for root in item.roots):
        return False
    if token == item.path:
        return True
    if item.directory and token in (f"{item.path}/SKILL.md", f"{item.path}/AGENT.md"):
        return True
    return token.startswith(item.path + "/")


def _stand_in_text(file: str, text: str) -> list[dict]:
    if file in _EXEMPT or not _STAND_IN.search(text):
        return []
    return [_finding(file, 1, "stand_in_name")]


def _stand_in_lines(file: str, text: str, only: set[int] | None) -> list[dict]:
    if file in _EXEMPT:
        return []
    found = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if only is not None and lineno not in only:
            continue
        if _STAND_IN.search(line):
            found.append(_finding(file, lineno, "stand_in_name"))
    return found


def _fingerprints(
    file: str, text: str, shingles: set[str], added: set[int] | None
) -> list[dict]:
    found = []
    seen: set[str] = set()
    for phrase, lines in _shingles(text):
        if phrase not in shingles or phrase in seen:
            continue
        if added is None:
            line = lines[0]
        else:
            hits = [number for number in lines if number in added]
            if not hits:
                continue
            line = hits[0]
        seen.add(phrase)
        found.append(_finding(file, line, "fingerprint", match_sha256=_short_hash(phrase)))
    return found


def _finding(file: str, line: int, rule: str, *, match_sha256: str | None = None) -> dict:
    item = {"file": file, "line": line, "rule": rule, "detail": _DETAILS[rule], "fix": FIX}
    if match_sha256 is not None:
        item["match_sha256"] = match_sha256
    return item


def _counts(findings: list[dict]) -> dict[str, int]:
    counts = {"item_path": 0, "stand_in_name": 0, "fingerprint": 0}
    for item in findings:
        counts[item["rule"]] += 1
    return counts


def _short_hash(phrase: str) -> str:
    return hashlib.sha256(phrase.encode()).hexdigest()[:16]


# --- normalization ----------------------------------------------------------------


def _shingles(text: str):
    words = _words(text)
    if len(words) < N:
        return
    for start in range(len(words) - N + 1):
        window = words[start:start + N]
        yield " ".join(word for word, _line in window), [line for _word, line in window]


def _words(text: str) -> list[tuple[str, int]]:
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                start = index + 1
                break
    words: list[tuple[str, int]] = []
    for lineno, line in enumerate(lines[start:], start=start + 1):
        if _FENCE.match(line.strip()):
            continue
        pieces: list[str] = []
        for char in _ATX.sub("", line, count=1):
            pieces.append(char.lower() if char.isalpha() else " ")
        for word in "".join(pieces).split():
            if len(word) == 1:
                continue
            words.append((word, lineno))
    return words


def _tokens(text: str):
    for lineno, line in enumerate(text.splitlines(), 1):
        for match in _TOKEN.finditer(line):
            token = _clean_token(match.group(0).rstrip("."))
            if token is not None:
                yield lineno, token


def _clean_token(token: str) -> str | None:
    parts = token.split("/")
    if len(parts) < 2 or any(part in ("", ".", "..") for part in parts):
        return None
    return "/".join(parts)


# --- git ---------------------------------------------------------------------------


def _git(cwd: Path, *args: str, text: bool = True):
    blob = projects.git_bytes(cwd, "-c", "core.quotepath=false", *args)
    if blob is None:
        return None
    if text:
        return blob.decode("utf-8", "surrogateescape")
    return blob


def _parse_raw(blob: str) -> list[dict]:
    parts = blob.split("\0")
    entries = []
    index = 0
    while index < len(parts):
        header = parts[index]
        index += 1
        if not header or index >= len(parts):
            continue
        first = parts[index]
        index += 1
        body = header[1:] if header.startswith(":") else header
        bits = body.split()
        if len(bits) < 5:
            continue
        status = bits[4]
        path = first
        if status[:1] in "RC":
            if index >= len(parts):
                break
            path = parts[index]
            index += 1
        entries.append({"status": status, "mode": bits[1], "path": path})
    return entries


def _added_lines(diff: str, entries: list[dict]) -> dict[str, set[int] | None]:
    """Added new-file line numbers, keyed by the post-image path.

    Sections and raw entries are paired in order. A type change (`T`) owns two
    patch sections; every other entry owns one. `+++` and `---` count as headers
    only while no hunk lines remain; a hunk's `@@` new-line count decides that.
    Inside a hunk, text that starts with `++ ` is an added line, not a new file
    header.

    When the section count does not match, every entry maps to `None` so the
    caller scans that file's whole post-image. A mismatch never yields an empty
    line set, and it never drops the other files.
    """
    sections = _diff_sections(diff)
    spans = [2 if entry["status"][:1] == "T" else 1 for entry in entries]
    if sum(spans) != len(sections):
        return {entry["path"]: None for entry in entries}
    added: dict[str, set[int] | None] = {}
    cursor = 0
    for entry, span in zip(entries, spans):
        lines: set[int] = set()
        for section in sections[cursor:cursor + span]:
            lines.update(_hunk_added(section))
        cursor += span
        path = entry["path"]
        prior = added.get(path)
        if isinstance(prior, set):
            lines.update(prior)
        added[path] = lines
    return added


def _diff_sections(diff: str) -> list[list[str]]:
    sections: list[list[str]] = []
    current: list[str] | None = None
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            current = [line]
            sections.append(current)
            continue
        if current is not None:
            current.append(line)
    return sections


def _hunk_added(section: list[str]) -> set[int]:
    found: set[int] = set()
    remaining = 0
    new_line = 0
    for line in section:
        if remaining > 0:
            if line.startswith("\\"):
                continue
            if line.startswith("+"):
                found.add(new_line)
                new_line += 1
                remaining -= 1
            elif line.startswith("-"):
                continue
            else:
                new_line += 1
                remaining -= 1
            continue
        hunk = _HUNK.match(line)
        if hunk:
            new_line = int(hunk.group(1))
            remaining = int(hunk.group(2) or "1")
    return found
