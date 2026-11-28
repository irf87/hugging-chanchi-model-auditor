"""`chanchi privacy check` against synthetic registered projects only.

Design: docs/designs/private-work-guard.md, Part 1 and Part 5. The hash-audit round trip
belongs to the next session and is not here. No real project name, path or item text.
"""

import hashlib
import io
import json
import os
import subprocess
from pathlib import Path

import pytest

from chanchi import cli, inventory, privacy, projects

ROOT = Path(__file__).resolve().parents[1]
HOOKS = ROOT / ".githooks"
ITEM = ".agents/skills/secret-widget"
FIX = "move the content to SYNC/"
# Eight-word shingles. Disjoint vocabularies so adjacent lines cannot form another hit.
PHRASE = "crimson lantern vendor matrix pebble orbit velvet cascade"
SHARED = "amber harbor signal maple quiet river cedar plank"
BOILER = "weekday notes describe the public command and nothing else"
SELF = "marble cactus violin quartz nebula kettle indigo thistle"
OTHER = "saffron compass granite willow comet badger ivory fennel"
LICENSE_PHRASE = "copper anvil marble spindle river flint cedar yarn"
CODE_PHRASE = "violet anchor pebble comet willow granite badger fennel"
LETTERS = "a b c d e f g h"
FILLED = "alpha b beta c gamma d delta e epsilon f zeta g eta h theta"
BARE = "alpha beta gamma delta epsilon zeta eta theta"


def _git(repo, *args, check=True, env=None):
    result = subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, env=env, check=False
    )
    if check and result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout or f"git {args[0]} failed")
    return result


def _init(repo: Path) -> Path:
    repo.mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    return repo


def _commit(repo: Path, message: str = "init") -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _skill(name: str, body: str) -> str:
    return f"---\nname: {name}\ndescription: Synthetic fixture.\n---\n\n{body}\n"


def _put(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _consumer(tmp_path, conn, slug: str, body: str, rel: str = ITEM) -> Path:
    root = _init(tmp_path / slug)
    _put(root, f"{rel}/SKILL.md", _skill(Path(rel).name, body))
    projects.register(conn, root)
    inventory.scan(conn, project=slug)
    return root


def _tree(tmp_path, monkeypatch, name: str = "synthetic-consumer-tree") -> Path:
    repo = _init(tmp_path / name)
    _put(repo, "README.md", "public tree\n")
    _commit(repo, "init")
    monkeypatch.chdir(repo)
    return repo


def _stage(repo: Path, rel: str, text: str) -> None:
    _put(repo, rel, text)
    _git(repo, "add", "--", rel)


def _run(capsys, *argv):
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


def _ok(capsys, *argv):
    code, out, err = _run(capsys, *argv)
    assert code == 0, err or out
    payload = json.loads(out)
    assert payload["ok"] is True
    assert err == ""
    return payload


def _fail(capsys, *argv):
    code, out, err = _run(capsys, *argv)
    assert code == 2, err or out
    assert out == ""
    payload = json.loads(err)
    assert payload["ok"] is False
    return payload["error"]


def _findings(error, rule):
    found = [item for item in error["details"]["findings"] if item["rule"] == rule]
    assert found, error
    return found


def _shingle_hash(phrase: str) -> str:
    return hashlib.sha256(phrase.encode()).hexdigest()[:16]


def _no_secret(blob: str, *secrets: str) -> None:
    for secret in secrets:
        assert secret not in blob


# --- staged rules ------------------------------------------------------------------------


def test_privacy_check_rejects_item_path(tmp_path, conn, monkeypatch, capsys):
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/quote.md", f"The notes live at {ITEM} in the fixture.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["code"] == "privacy_leak"
    found = _findings(error, "item_path")
    assert found[0]["file"] == "docs/quote.md"
    assert found[0]["line"] == 1
    assert found[0]["fix"] == FIX
    assert "match_sha256" not in found[0]
    assert error["details"]["counts"]["item_path"] == len(found)
    assert sum(error["details"]["counts"].values()) == len(error["details"]["findings"])
    assert str(len(error["details"]["findings"])) in error["message"]
    _no_secret(json.dumps(error), ITEM, PHRASE, str(tmp_path))


def test_privacy_check_rejects_fingerprint(tmp_path, conn, monkeypatch, capsys):
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/quote.md", f"{PHRASE}\n")
    error = _fail(capsys, "privacy", "check")
    found = _findings(error, "fingerprint")
    assert found[0]["file"] == "docs/quote.md"
    assert found[0]["line"] == 1
    assert found[0]["detail"] == "sequence matches a consumer item"
    assert found[0]["fix"] == FIX
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)
    assert "item_path" not in {item["rule"] for item in error["details"]["findings"]}
    _no_secret(json.dumps(error), PHRASE, ITEM, str(tmp_path))


def test_privacy_check_accepts_boilerplate(tmp_path, conn, monkeypatch, capsys):
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/note.md", f"{BOILER}\n")
    payload = _ok(capsys, "privacy", "check", "--staged")
    assert payload == {"ok": True}


def test_privacy_check_rejects_stand_in(tmp_path, conn, monkeypatch, capsys):
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/note.md", "See Project B before publishing.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    found = _findings(error, "stand_in_name")
    assert found[0]["file"] == "docs/note.md"
    assert found[0]["line"] == 1
    assert found[0]["fix"] == FIX
    assert "match_sha256" not in found[0]
    _no_secret(json.dumps(error), "Project B", "project-b")


def test_privacy_check_counts_only_omits_private_text(tmp_path, conn, monkeypatch, capsys):
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/quote.md", f"{PHRASE}\n")
    code, out, err = _run(capsys, "privacy", "check", "--staged", "--counts-only")
    assert code == 2
    assert out == ""
    payload = json.loads(err)
    assert payload["ok"] is False
    error = payload["error"]
    assert error["code"] == "privacy_leak"
    assert set(error["details"]) == {"counts", "scan_warnings"}
    assert error["details"]["counts"]["fingerprint"] >= 1
    assert str(sum(error["details"]["counts"].values())) in error["message"]
    _no_secret(out + err, PHRASE, ITEM, "crimson", "secret-widget", str(tmp_path))


def test_privacy_check_allowlist_ignores_staged_skill(tmp_path, conn, monkeypatch, capsys):
    """A consumer phrase staged into skills/ but not committed is still a fingerprint."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "skills/demo/SKILL.md", _skill("demo", BOILER))
    _commit(repo, "public skill")
    _stage(repo, "skills/demo/SKILL.md", _skill("demo", PHRASE))
    error = _fail(capsys, "privacy", "check", "--staged")
    found = _findings(error, "fingerprint")
    assert found[0]["file"] == "skills/demo/SKILL.md"
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)
    _no_secret(json.dumps(error), PHRASE)


def test_privacy_check_allowlist_suppresses_head_boilerplate(tmp_path, conn, monkeypatch, capsys):
    """Shingles already in skills/ or agents/ at HEAD are not consumer hits."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", SHARED)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "skills/public-skill/SKILL.md", _skill("public-skill", SHARED))
    _commit(repo, "shared boilerplate")
    rows = conn.execute("SELECT path FROM project_items").fetchall()
    assert any(row["path"] == ITEM for row in rows)
    _stage(repo, "docs/note.md", f"{SHARED}\n")
    payload = _ok(capsys, "privacy", "check", "--staged")
    assert payload == {"ok": True}


def test_privacy_check_ignores_license_and_code_but_detects_prose(tmp_path, conn, monkeypatch, capsys):
    """A license file and a code file are not fingerprinted; prose still is."""
    root = _init(tmp_path / "synthetic-consumer-one")
    _put(root, f"{ITEM}/SKILL.md", _skill("secret-widget", PHRASE))
    _put(root, f"{ITEM}/LICENSE", LICENSE_PHRASE + "\n")
    _put(root, f"{ITEM}/tool.py", CODE_PHRASE + "\n")
    projects.register(conn, root)
    inventory.scan(conn, project="synthetic-consumer-one")
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "LICENSE", LICENSE_PHRASE + "\n")
    _stage(repo, "src/tool.py", CODE_PHRASE + "\n")
    _stage(repo, "docs/copied.md", f"{LICENSE_PHRASE}\n{CODE_PHRASE}\n")
    payload = _ok(capsys, "privacy", "check", "--staged")
    assert payload == {"ok": True}
    _stage(repo, "docs/quote.md", PHRASE + "\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    found = _findings(error, "fingerprint")
    assert [item["file"] for item in found] == ["docs/quote.md"]
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)
    _no_secret(json.dumps(error), PHRASE, LICENSE_PHRASE, CODE_PHRASE, ITEM, str(tmp_path))


def test_privacy_check_ignores_single_letter_tokens(tmp_path, conn, monkeypatch, capsys):
    """One-character tokens are dropped before shingling."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", LETTERS)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/letters.md", LETTERS + "\n")
    payload = _ok(capsys, "privacy", "check", "--staged")
    assert payload == {"ok": True}
    _consumer(tmp_path, conn, "synthetic-consumer-two", FILLED, rel=".agents/skills/filled-widget")
    _stage(repo, "docs/bare.md", BARE + "\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    found = _findings(error, "fingerprint")
    assert [item["file"] for item in found] == ["docs/bare.md"]
    assert found[0]["match_sha256"] == _shingle_hash(BARE)


def test_privacy_check_allowlists_src_at_head(tmp_path, conn, monkeypatch, capsys):
    """Public code under src/ at HEAD is allowlisted; a copy in other prose is not a hit."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "src/constants.py", f"VALUES = ({PHRASE!r},)\n")
    _commit(repo, "public constants")
    _stage(repo, "docs/plan.md", f"The notes quote {PHRASE}.\n")
    payload = _ok(capsys, "privacy", "check", "--staged")
    assert payload == {"ok": True}


def test_privacy_check_allowlists_readme_and_feature_map(tmp_path, conn, monkeypatch, capsys):
    """README.md and FEATURE_MAP.md at HEAD are allowlist sources; other prose is not."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", SHARED)
    _consumer(tmp_path, conn, "synthetic-consumer-two", OTHER, rel=".agents/skills/other-widget")
    _consumer(tmp_path, conn, "synthetic-consumer-three", PHRASE, rel=".agents/skills/third-widget")
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "README.md", SHARED + "\n")
    _put(repo, "FEATURE_MAP.md", OTHER + "\n")
    _commit(repo, "public references")
    _stage(repo, "docs/note.md", f"{SHARED}\n{OTHER}\n{PHRASE}\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    found = _findings(error, "fingerprint")
    assert [item["match_sha256"] for item in found] == [_shingle_hash(PHRASE)]
    assert found[0]["file"] == "docs/note.md"


def test_unregistered_checkout_and_linked_worktree_are_excluded(tmp_path, conn, monkeypatch, capsys):
    main = _init(tmp_path / "synthetic-consumer-self")
    _put(main, ".agents/skills/self-item/SKILL.md", _skill("self-item", SELF))
    _commit(main, "self")
    projects.register(conn, main)
    inventory.scan(conn, project="synthetic-consumer-self")
    linked = tmp_path / "synthetic-linked"
    _git(main, "worktree", "add", "-q", str(linked), "-b", "linked")
    other = _init(tmp_path / "synthetic-unregistered")
    _put(other, ".agents/skills/other-item/SKILL.md", _skill("other-item", OTHER))
    _commit(other, "other")
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    monkeypatch.chdir(linked)
    _stage(linked, "docs/note.md", f"{SELF}\n{OTHER}\n{PHRASE}\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    found = _findings(error, "fingerprint")
    assert [item["match_sha256"] for item in found] == [_shingle_hash(PHRASE)]
    assert error["details"]["counts"]["fingerprint"] == 1
    _no_secret(json.dumps(error), SELF, OTHER, PHRASE, str(tmp_path))


def test_privacy_check_tracked_rejects_committed_fingerprint(tmp_path, conn, monkeypatch, capsys):
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "docs/quote.md", f"{PHRASE}\n")
    _commit(repo, "quoted")
    error = _fail(capsys, "privacy", "check", "--tracked")
    found = _findings(error, "fingerprint")
    assert found[0]["file"] == "docs/quote.md"
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)


def test_privacy_check_path_and_text(tmp_path, conn, monkeypatch, capsys):
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "docs/quote.md", f"See {ITEM} for the fixture.\n")
    error = _fail(capsys, "privacy", "check", "--path", "docs/quote.md")
    assert _findings(error, "item_path")[0]["file"] == "docs/quote.md"
    monkeypatch.setattr("sys.stdin", io.StringIO(PHRASE + "\n"))
    error = _fail(capsys, "privacy", "check", "--text", "(stdin)")
    found = _findings(error, "fingerprint")
    assert found[0]["file"] == "(stdin)"
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)


def test_privacy_check_refuses_a_sync_path(tmp_path, conn, monkeypatch, capsys):
    sync_root = tmp_path / "sync-root"
    sync_root.mkdir()
    monkeypatch.setenv("CHANCHI_SYNC", str(sync_root))
    note = _put(sync_root, "note.txt", f"{PHRASE}\n")
    _tree(tmp_path, monkeypatch)
    error = _fail(capsys, "privacy", "check", "--path", str(note))
    assert error["code"] == "invalid_value"
    assert error["field"] == "path"
    _no_secret(json.dumps(error), PHRASE, str(sync_root))


def test_privacy_check_does_not_create_a_database(tmp_path, monkeypatch, capsys):
    db_path = tmp_path / "missing" / "chanchi.db"
    monkeypatch.setenv("CHANCHI_DB", str(db_path))
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/note.md", f"{BOILER}\n")
    payload = _ok(capsys, "privacy", "check", "--counts-only")
    assert payload["scan_warnings"] == [
        {"code": "corpus_empty", "reason": "no consumer items are available"}
    ]
    assert payload["counts"] == {"item_path": 0, "stand_in_name": 0, "fingerprint": 0}
    assert not db_path.exists()


def test_privacy_check_pre_commit_hook(tmp_path, monkeypatch):
    db_path = tmp_path / "missing" / "chanchi.db"
    monkeypatch.setenv("CHANCHI_DB", str(db_path))
    env = os.environ.copy()
    repo = _init(tmp_path / "synthetic-hook-repo")
    _git(repo, "config", "core.hooksPath", str(HOOKS))
    _put(repo, "readme.txt", "initial public note\n")
    _commit(repo, "init")

    def _git_env():
        cleaned = env.copy()
        for key in list(cleaned):
            if key.startswith("GIT_"):
                del cleaned[key]
        cleaned["CHANCHI_DB"] = str(db_path)
        return cleaned

    def leak(result):
        assert result.returncode != 0, result.stderr or result.stdout
        start = result.stderr.find("{")
        assert start != -1, result.stderr or result.stdout
        payload, _ = json.JSONDecoder().raw_decode(result.stderr[start:])
        assert payload["ok"] is False
        assert payload["error"]["code"] == "privacy_leak"
        _no_secret(result.stdout + result.stderr, "uv run", "No such file")
        return payload

    _put(repo, "added.txt", "See Project B before publishing.\n")
    _git(repo, "add", "--", "added.txt")
    leak(_git(repo, "commit", "-m", "add path", "--", "added.txt", check=False, env=_git_env()))
    hook = _git(repo, "diff", "--cached", "--quiet", check=False, env=_git_env())
    assert hook.returncode != 0  # the stand-in is still staged
    direct = subprocess.run(
        [str(HOOKS / "pre-commit")], cwd=repo, capture_output=True, text=True, env=_git_env(), check=False
    )
    assert direct.returncode == 2, direct.stderr or direct.stdout
    direct_payload, _ = json.JSONDecoder().raw_decode(direct.stderr[direct.stderr.find("{"):])
    assert direct_payload["error"]["code"] == "privacy_leak"

    _git(repo, "reset", "-q")
    readme = repo / "readme.txt"
    readme.write_text("initial public note\nSee Project B before publishing.\n", encoding="utf-8")
    leak(_git(repo, "commit", "-a", "-m", "edit tracked", check=False, env=_git_env()))
    assert not db_path.exists()


def test_privacy_check_sees_the_corpus_with_hook_git_env(tmp_path, conn, monkeypatch, capsys):
    """GIT_DIR and GIT_INDEX_FILE must not hide a consumer corpus from the check."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/quote.md", f"{PHRASE}\n")
    git_dir = _git(repo, "rev-parse", "--absolute-git-dir").stdout.strip()
    monkeypatch.setenv("GIT_DIR", git_dir)
    monkeypatch.setenv("GIT_INDEX_FILE", f"{git_dir}/index")
    error = _fail(capsys, "privacy", "check", "--counts-only")
    assert error["details"]["counts"]["fingerprint"] >= 1
    assert all(item["code"] != "corpus_empty" for item in error["details"]["scan_warnings"])
    _no_secret(json.dumps(error), PHRASE, ITEM, str(tmp_path))


def test_privacy_check_pre_commit_hook_rejects_consumer_fingerprint(tmp_path, conn, db_env):
    """The real pre-commit hook rejects a consumer phrase in a linked worktree.

    Git exports GIT_DIR for a linked worktree. Both commit forms must still fail
    with a fingerprint hit. `git commit <path>` reads a temporary index, so a
    stand-in staged beside that path must not be part of the result.
    """
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    main = _init(tmp_path / "synthetic-hook-main")
    _put(main, "readme.txt", "initial public note\n")
    _commit(main, "init")
    repo = tmp_path / "synthetic-hook-repo"
    _git(main, "worktree", "add", "-q", str(repo), "-b", "hook-side")
    _git(repo, "config", "core.hooksPath", str(HOOKS))

    def _git_env():
        cleaned = os.environ.copy()
        for key in list(cleaned):
            if key.startswith("GIT_"):
                del cleaned[key]
        cleaned["CHANCHI_DB"] = str(db_env)
        return cleaned

    def leak(result):
        assert result.returncode != 0, result.stderr or result.stdout
        start = result.stderr.find("{")
        assert start != -1, result.stderr or result.stdout
        payload, _ = json.JSONDecoder().raw_decode(result.stderr[start:])
        assert payload["ok"] is False
        error = payload["error"]
        assert error["code"] == "privacy_leak"
        assert error["details"]["counts"]["fingerprint"] >= 1
        _no_secret(result.stdout + result.stderr, PHRASE, ITEM, "Project B", str(tmp_path))
        return error

    _put(repo, "docs/leak.md", "See Project B before publishing.\n")
    _put(repo, "docs/quote.md", f"{PHRASE}\n")
    _git(repo, "add", "--", "docs/leak.md", "docs/quote.md", env=_git_env())
    error = leak(_git(repo, "commit", "-m", "add path", "--", "docs/quote.md", check=False, env=_git_env()))
    assert error["details"]["counts"]["stand_in_name"] == 0
    _git(repo, "reset", "-q", env=_git_env())
    (repo / "readme.txt").write_text(f"initial public note\n{PHRASE}\n", encoding="utf-8")
    leak(_git(repo, "commit", "-a", "-m", "edit tracked", check=False, env=_git_env()))


def test_privacy_command_takes_no_project_flag(capsys):
    error = _fail(capsys, "privacy", "check", "--project", "synthetic-consumer-one")
    assert error["code"] == "invalid_value"


@pytest.mark.parametrize("extra", [["--tracked"], ["--path", "docs/note.md"], ["--text", "(stdin)"]])
def test_privacy_modes_are_mutually_exclusive(tmp_path, monkeypatch, capsys, extra):
    _tree(tmp_path, monkeypatch)
    error = _fail(capsys, "privacy", "check", "--staged", *extra)
    assert error["code"] == "invalid_value"


# --- staged diff mapping and tracked HEAD ---------------------------------------------


def _reset(repo: Path) -> None:
    _git(repo, "reset", "-q")


def test_privacy_check_plus_plus_added_line_keeps_later_hits(tmp_path, conn, monkeypatch, capsys):
    """A first added line of `++ note` must not drop later fingerprint and stand-in hits."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/plain.md", f"{PHRASE}\n")
    plain = _fail(capsys, "privacy", "check", "--staged")
    assert plain["details"]["counts"]["fingerprint"] == 1
    _reset(repo)
    _stage(repo, "docs/plus.md", f"++ note\n{PHRASE} Project A\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 1, "fingerprint": 1}
    found = _findings(error, "fingerprint")
    assert found[0]["file"] == "docs/plus.md"
    assert found[0]["line"] == 2
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)
    assert _findings(error, "stand_in_name")[0]["line"] == 2
    _no_secret(json.dumps(error), PHRASE, "Project A", ITEM, str(tmp_path))


def test_privacy_check_staged_special_paths_keep_hits(tmp_path, conn, monkeypatch, capsys):
    """Space, quote and tab in a staged path still map added lines to that path."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    names = ("docs/my leak.md", 'docs/say"quote.md', "docs/tab\tname.md")
    body = f"{PHRASE}\nProject B\n"
    for name in names:
        _stage(repo, name, body)
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 3, "fingerprint": 3}
    assert {item["file"] for item in _findings(error, "fingerprint")} == set(names)
    assert {item["file"] for item in _findings(error, "stand_in_name")} == set(names)
    _no_secret(json.dumps(error), PHRASE, "Project B", ITEM, str(tmp_path))


def test_privacy_check_staged_ignores_mnemonic_prefix(tmp_path, conn, monkeypatch, capsys):
    """`diff.mnemonicPrefix` must not hide added-line fingerprint and stand-in hits."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _git(repo, "config", "diff.mnemonicPrefix", "true")
    _stage(repo, "docs/a.md", f"The notes live at {ITEM} in the fixture.\n{PHRASE}\nProject A\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 1, "stand_in_name": 1, "fingerprint": 1}
    assert _findings(error, "item_path")[0]["file"] == "docs/a.md"
    assert _findings(error, "fingerprint")[0]["match_sha256"] == _shingle_hash(PHRASE)
    _no_secret(json.dumps(error), PHRASE, "Project A", ITEM, str(tmp_path))


def test_privacy_check_staged_ignores_external_diff(tmp_path, conn, monkeypatch, capsys):
    """`diff.external` must not replace the staged unified diff."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    script = tmp_path / "external-diff"
    script.write_text("#!/bin/sh\nprintf 'external\\n'\n", encoding="utf-8")
    script.chmod(0o755)
    _git(repo, "config", "diff.external", str(script))
    _stage(repo, "docs/a.md", f"{PHRASE}\nProject A\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 1, "fingerprint": 1}
    assert _findings(error, "fingerprint")[0]["file"] == "docs/a.md"
    _no_secret(json.dumps(error), PHRASE, "Project A", ITEM, str(tmp_path))


def test_privacy_check_staged_noprefix_keeps_literal_b_path(tmp_path, conn, monkeypatch, capsys):
    """`diff.noprefix` keeps an ordinary path and a path that itself starts with `b/`."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _git(repo, "config", "diff.noprefix", "true")
    _stage(repo, "docs/a.md", f"{PHRASE}\n")
    ordinary = _fail(capsys, "privacy", "check", "--staged")
    assert ordinary["details"]["counts"]["fingerprint"] == 1
    assert _findings(ordinary, "fingerprint")[0]["file"] == "docs/a.md"
    _reset(repo)
    _stage(repo, "b/leak.md", f"{PHRASE}\nProject A\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 1, "fingerprint": 1}
    assert _findings(error, "fingerprint")[0]["file"] == "b/leak.md"
    _no_secret(json.dumps(error), PHRASE, "Project A", ITEM, str(tmp_path))


def test_privacy_check_item_path_ignores_sentence_period(tmp_path, conn, monkeypatch, capsys):
    """A stored directory or agent file at the end of a sentence is still an item path."""
    agent = ".claude/agents/helper.md"
    root = _init(tmp_path / "synthetic-consumer-one")
    _put(root, f"{ITEM}/SKILL.md", _skill("secret-widget", BOILER))
    _put(root, agent, "---\nname: helper\ndescription: Synthetic fixture.\n---\n\nhelper notes\n")
    projects.register(conn, root)
    inventory.scan(conn, project="synthetic-consumer-one")
    stored = {row["path"] for row in conn.execute("SELECT path FROM project_items")}
    assert ITEM in stored
    assert agent in stored
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/dir.md", f"The notes live at {ITEM}.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    assert _findings(error, "item_path")[0]["file"] == "docs/dir.md"
    _reset(repo)
    _stage(repo, "docs/agent.md", f"See {agent}.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    assert _findings(error, "item_path")[0]["file"] == "docs/agent.md"
    _reset(repo)
    _stage(repo, "docs/bare.md", f"The notes live at {ITEM} today.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    _no_secret(json.dumps(error), ITEM, agent, str(tmp_path))


def test_privacy_check_hash_joins_are_separate_words(tmp_path, conn, monkeypatch, capsys):
    """A leading heading marker stays a fingerprint, and `#` between words does too."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/heading.md", f"# {PHRASE}\n")
    heading = _fail(capsys, "privacy", "check", "--staged")
    assert heading["details"]["counts"]["fingerprint"] == 1
    _reset(repo)
    _stage(repo, "docs/hashed.md", "#".join(PHRASE.split()) + "\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["fingerprint"] == 1
    found = _findings(error, "fingerprint")
    assert found[0]["file"] == "docs/hashed.md"
    assert found[0]["match_sha256"] == _shingle_hash(PHRASE)
    _no_secret(json.dumps(error), PHRASE, ITEM, str(tmp_path))


def test_privacy_check_tracked_reads_head_after_cached_removal(tmp_path, conn, monkeypatch, capsys):
    """`--tracked` lists `HEAD`, including a blob removed from the index."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "docs/quote.md", f"{PHRASE}\n")
    _commit(repo, "quoted")
    clean = _fail(capsys, "privacy", "check", "--tracked")
    assert clean["details"]["counts"]["fingerprint"] == 1
    _git(repo, "rm", "--cached", "-q", "--", "docs/quote.md")
    error = _fail(capsys, "privacy", "check", "--tracked")
    assert error["details"]["counts"]["fingerprint"] == 1
    assert _findings(error, "fingerprint")[0]["file"] == "docs/quote.md"
    assert _findings(error, "fingerprint")[0]["match_sha256"] == _shingle_hash(PHRASE)
    _no_secret(json.dumps(error), PHRASE, ITEM, str(tmp_path))


def test_privacy_check_staged_symlink_to_file_keeps_both_hits(tmp_path, conn, monkeypatch, capsys):
    """A symlink replaced by a regular file must not hide that file or another add."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    link = repo / "docs" / "link.md"
    link.parent.mkdir(parents=True)
    link.symlink_to("target-note")
    _commit(repo, "link")
    link.unlink()
    link.write_text(f"{PHRASE}\nProject A\n", encoding="utf-8")
    _git(repo, "add", "--", "docs/link.md")
    _stage(repo, "docs/other.md", "See Project B before publishing.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 2, "fingerprint": 1}
    assert {item["file"] for item in _findings(error, "fingerprint")} == {"docs/link.md"}
    assert _findings(error, "fingerprint")[0]["line"] == 1
    assert _findings(error, "fingerprint")[0]["match_sha256"] == _shingle_hash(PHRASE)
    stand_in_lines = {item["file"]: item["line"] for item in _findings(error, "stand_in_name")}
    assert stand_in_lines == {"docs/link.md": 2, "docs/other.md": 1}
    _no_secret(json.dumps(error), PHRASE, "Project A", "Project B", ITEM, str(tmp_path))


def test_privacy_check_staged_file_to_symlink_keeps_other_file(tmp_path, conn, monkeypatch, capsys):
    """A regular file replaced by a symlink must not hide another added file."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, "docs/link.md", "old body\n")
    _commit(repo, "file")
    link = repo / "docs" / "link.md"
    link.unlink()
    link.symlink_to("public-note")
    _git(repo, "add", "--", "docs/link.md")
    _stage(repo, "docs/other.md", "See Project B before publishing.\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 1, "fingerprint": 0}
    found = _findings(error, "stand_in_name")
    assert found[0]["file"] == "docs/other.md"
    assert found[0]["line"] == 1
    _no_secret(json.dumps(error), PHRASE, "Project B", ITEM, str(tmp_path))


def test_added_lines_typechange_owns_two_sections():
    """A `T` entry consumes the delete section and the add section, then the next file."""
    diff = "\n".join([
        "diff --git a/docs/link.md b/docs/link.md",
        "@@ -1 +0,0 @@",
        "-target-note",
        "diff --git a/docs/link.md b/docs/link.md",
        "@@ -0,0 +1,2 @@",
        f"+{PHRASE}",
        "+Project A",
        "diff --git a/docs/other.md b/docs/other.md",
        "@@ -0,0 +1 @@",
        "+See Project B before publishing.",
    ])
    entries = [
        {"status": "T", "mode": "100644", "path": "docs/link.md"},
        {"status": "A", "mode": "100644", "path": "docs/other.md"},
    ]
    added = privacy._added_lines(diff, entries)
    assert added == {"docs/link.md": {1, 2}, "docs/other.md": {1}}


def test_added_lines_mismatch_does_not_silence_files():
    """A section/entry count mismatch scans the post-image instead of dropping every file."""
    diff = "\n".join([
        "diff --git a/docs/other.md b/docs/other.md",
        "@@ -0,0 +1,2 @@",
        f"+{PHRASE}",
        "+Project B",
        "diff --git a/docs/orphan.md b/docs/orphan.md",
        "@@ -0,0 +1 @@",
        "+orphan",
    ])
    entries = [{"status": "A", "mode": "100644", "path": "docs/other.md"}]
    added = privacy._added_lines(diff, entries)
    assert added["docs/other.md"] is None
    text = f"{PHRASE}\nProject B\n"
    assert privacy._stand_in_lines("docs/other.md", text, added["docs/other.md"])
    assert privacy._fingerprints("docs/other.md", text, {PHRASE}, added["docs/other.md"])


REF_NAME = "synthetic-consumer-x"
REF_ITEM = ".agents/skills/skill-chanchi-synthetic-consumer-x"
HIDDEN_PHRASE = "indigo thistle marble cactus violin quartz nebula kettle"


def _reference_root(tmp_path, name: str, body: str, item: str) -> Path:
    root = _init(tmp_path / name)
    _put(root, f"{item}/SKILL.md", _skill(Path(item).name, body))
    return root


def _link_reference(repo: Path, name: str, root: Path) -> None:
    folder = repo / "external-references"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).symlink_to(root, target_is_directory=True)


def _snapshot(root: Path) -> list[tuple]:
    rows = []
    for path in sorted(root.rglob("*")):
        st = path.lstat()
        rows.append((path.relative_to(root).as_posix(), st.st_mtime_ns, st.st_size))
    return rows


def _hide_database(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "missing-db" / "chanchi.db"
    monkeypatch.setenv("CHANCHI_DB", str(path))
    return path


def test_privacy_check_reads_external_references_without_a_database(tmp_path, monkeypatch, capsys):
    db_path = _hide_database(tmp_path, monkeypatch)
    root = _reference_root(tmp_path, REF_NAME, PHRASE, REF_ITEM)
    before = _snapshot(root)
    repo = _tree(tmp_path, monkeypatch)
    _link_reference(repo, REF_NAME, root)
    _stage(repo, "docs/quote.md", f"The notes live at {REF_ITEM} in the fixture.\n{PHRASE}\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    assert error["details"]["counts"]["fingerprint"] == 1
    assert _findings(error, "fingerprint")[0]["match_sha256"] == _shingle_hash(PHRASE)
    assert all(item["code"] != "corpus_empty" for item in error["details"]["scan_warnings"])
    assert not db_path.exists()
    assert _snapshot(root) == before
    _no_secret(json.dumps(error), PHRASE, REF_ITEM, REF_NAME, str(tmp_path), str(root))


def test_privacy_check_reads_external_references_from_a_linked_worktree(tmp_path, monkeypatch, capsys):
    _hide_database(tmp_path, monkeypatch)
    root = _reference_root(tmp_path, REF_NAME, PHRASE, REF_ITEM)
    repo = _tree(tmp_path, monkeypatch)
    _link_reference(repo, REF_NAME, root)
    worktree = tmp_path / "synthetic-consumer-tree-link"
    _git(repo, "worktree", "add", str(worktree))
    monkeypatch.chdir(worktree)
    _stage(worktree, "docs/quote.md", f"The notes live at {REF_ITEM} in the fixture.\n{PHRASE}\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    assert error["details"]["counts"]["fingerprint"] == 1
    _no_secret(json.dumps(error), PHRASE, REF_ITEM, str(root), str(worktree))


def test_privacy_check_ignores_dangling_file_and_self_references(tmp_path, monkeypatch, capsys):
    _hide_database(tmp_path, monkeypatch)
    repo = _tree(tmp_path, monkeypatch)
    _put(repo, f"{REF_ITEM}/SKILL.md", _skill(Path(REF_ITEM).name, PHRASE))
    folder = repo / "external-references"
    folder.mkdir()
    (folder / "dangling").symlink_to(tmp_path / "missing-synthetic-consumer")
    (folder / "a-file").symlink_to(repo / "README.md")
    (folder / "self").symlink_to(repo, target_is_directory=True)
    _stage(repo, "docs/quote.md", f"The notes live at {REF_ITEM} in the fixture.\n{PHRASE}\n")
    payload = _ok(capsys, "privacy", "check", "--staged")
    assert payload["scan_warnings"] == [
        {"code": "corpus_empty", "reason": "no consumer items are available"}
    ]
    assert payload["counts"]["item_path"] == 0
    assert payload["counts"]["fingerprint"] == 0


def test_privacy_check_does_not_follow_a_symlink_inside_a_reference(tmp_path, monkeypatch, capsys):
    _hide_database(tmp_path, monkeypatch)
    root = _reference_root(tmp_path, REF_NAME, PHRASE, REF_ITEM)
    hidden = _reference_root(
        tmp_path, "synthetic-consumer-hidden", HIDDEN_PHRASE,
        ".agents/skills/skill-chanchi-synthetic-consumer-hidden",
    )
    link = root / ".agents/skills/skill-chanchi-synthetic-consumer-hidden"
    link.symlink_to(
        hidden / ".agents/skills/skill-chanchi-synthetic-consumer-hidden",
        target_is_directory=True,
    )
    repo = _tree(tmp_path, monkeypatch)
    _link_reference(repo, REF_NAME, root)
    _stage(repo, "docs/quote.md", f"{HIDDEN_PHRASE}\n")
    payload = _ok(capsys, "privacy", "check", "--staged", "--counts-only")
    assert payload["counts"]["fingerprint"] == 0
    assert all(item["code"] != "corpus_empty" for item in payload["scan_warnings"])


def test_privacy_check_counts_a_registered_reference_once(tmp_path, conn, db_env, monkeypatch, capsys):
    root = _reference_root(tmp_path, REF_NAME, PHRASE, REF_ITEM)
    projects.register(conn, root)
    inventory.scan(conn, project=REF_NAME)
    before_db = db_env.read_bytes()
    before_tree = _snapshot(root)
    repo = _tree(tmp_path, monkeypatch)
    _link_reference(repo, REF_NAME, root)
    _stage(repo, "docs/quote.md", f"The notes live at {REF_ITEM} in the fixture.\n{PHRASE}\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    assert error["details"]["counts"]["fingerprint"] == 1
    assert db_env.read_bytes() == before_db
    assert _snapshot(root) == before_tree
    _no_secret(json.dumps(error), PHRASE, REF_ITEM, str(root))


def test_privacy_check_scans_registered_reference_with_no_items(
    tmp_path, conn, db_env, monkeypatch, capsys
):
    """A registered project with no project_items rows is still read from the link."""
    root = _reference_root(tmp_path, REF_NAME, PHRASE, REF_ITEM)
    projects.register(conn, root)
    assert conn.execute("SELECT COUNT(*) FROM project_items").fetchone()[0] == 0
    before_db = db_env.read_bytes()
    repo = _tree(tmp_path, monkeypatch)
    _link_reference(repo, REF_NAME, root)
    _stage(repo, "docs/quote.md", f"The notes live at {REF_ITEM} in the fixture.\n{PHRASE}\n")
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"]["item_path"] == 1
    assert error["details"]["counts"]["fingerprint"] == 1
    assert db_env.read_bytes() == before_db
    _no_secret(json.dumps(error), PHRASE, REF_ITEM, str(root))


def test_privacy_check_staged_section_mismatch_is_not_silent(tmp_path, conn, monkeypatch, capsys):
    """An extra patch section must not turn a staged hit into a clean result."""
    _consumer(tmp_path, conn, "synthetic-consumer-one", PHRASE)
    repo = _tree(tmp_path, monkeypatch)
    _stage(repo, "docs/other.md", f"{PHRASE}\nProject B\n")
    real = privacy._git

    def extra_section(cwd, *args, text=True):
        blob = real(cwd, *args, text=text)
        if text and isinstance(blob, str) and "-U0" in args:
            return blob + (
                "diff --git a/docs/orphan.md b/docs/orphan.md\n"
                "@@ -0,0 +1 @@\n"
                "+orphan\n"
            )
        return blob

    monkeypatch.setattr(privacy, "_git", extra_section)
    error = _fail(capsys, "privacy", "check", "--staged")
    assert error["details"]["counts"] == {"item_path": 0, "stand_in_name": 1, "fingerprint": 1}
    assert _findings(error, "fingerprint")[0]["file"] == "docs/other.md"
    assert _findings(error, "stand_in_name")[0]["file"] == "docs/other.md"
    _no_secret(json.dumps(error), PHRASE, "Project B", ITEM, str(tmp_path))
