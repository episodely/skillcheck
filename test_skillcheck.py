from skillcheck import check_file, check_tree, parse_frontmatter, main

GOOD = """---
name: pdf-tools
description: Extract and merge PDF files. Use when the user asks to read, split or merge a PDF document.
---
# PDF tools
Run the scripts in this folder to work with PDF files. See [guide](guide.md).
"""

def w(tmp_path, text, name="SKILL.md"):
    p = tmp_path / name
    p.write_text(text)
    return str(p)

def codes(issues): return {c for _, c, _ in issues}

def test_parse():
    meta, body = parse_frontmatter(GOOD)
    assert meta["name"] == "pdf-tools" and body.startswith("# PDF")

def test_no_frontmatter(tmp_path):
    assert "no-frontmatter" in codes(check_file(w(tmp_path, "# hi"))[0])

def test_dead_link(tmp_path):
    assert "dead-link" in codes(check_file(w(tmp_path, GOOD))[0])

def test_ok_with_link(tmp_path):
    (tmp_path / "guide.md").write_text("x")
    assert codes(check_file(w(tmp_path, GOOD))[0]) == set()

def test_bad_name(tmp_path):
    t = GOOD.replace("pdf-tools", "PDF Tools")
    assert "bad-name" in codes(check_file(w(tmp_path, t))[0])

def test_no_trigger(tmp_path):
    t = GOOD.replace("Use when the user asks to read, split or merge a PDF document.", "Handles PDF files in various helpful ways")
    assert "no-trigger" in codes(check_file(w(tmp_path, t))[0])

def test_duplicates(tmp_path):
    for d in ("a", "b"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "guide.md").write_text("x")
        (tmp_path / d / "SKILL.md").write_text(GOOD)
    res = check_tree(str(tmp_path))
    assert all("duplicate-name" in codes(i) for i in res.values())

# --- adversarial / string-edge regression tests ---
import json

def run(tmp_path, text, name="SKILL.md", enc="utf-8"):
    p = tmp_path / name
    p.write_bytes(text.encode(enc) if isinstance(text, str) else text)
    return str(p)

def test_bom_does_not_hide_frontmatter(tmp_path):
    p = run(tmp_path, "\ufeff" + GOOD)
    (tmp_path / "guide.md").write_text("x")
    assert codes(check_file(p)[0]) == set()

def test_crlf_frontmatter_parses(tmp_path):
    p = run(tmp_path, GOOD.replace("\n", "\r\n"))
    (tmp_path / "guide.md").write_text("x")
    issues, name = check_file(p)
    assert name == "pdf-tools" and codes(issues) == set()

def test_unterminated_frontmatter(tmp_path):
    p = run(tmp_path, "---\nname: pdf-tools\ndescription: Handles PDFs\n# body starts here\n")
    assert "unterminated-frontmatter" in codes(check_file(p)[0])

def test_empty_and_tiny_files(tmp_path):
    for text in ("", "\n", "---\n---\n", "\x00\x01"):
        p = run(tmp_path, text)
        assert check_file(p)[0]

def test_invalid_utf8_is_an_issue_not_a_crash(tmp_path):
    p = run(tmp_path, b"---\nname: pdf-tools\ndescription: Caf\xe9 tools for reading and merging PDFs when asked\n---\nbody text here that is long enough to pass the empty body check ok\n")
    assert "unreadable" in codes(check_file(p)[0])

def test_main_missing_path_is_clean(tmp_path, capsys):
    rc = main([str(tmp_path / "nope")])
    err = capsys.readouterr().err
    assert rc == 2 and "no such file" in err and "Traceback" not in err

def test_main_single_file_argument(tmp_path, capsys):
    p = run(tmp_path, GOOD)
    (tmp_path / "guide.md").write_text("x")
    assert main([p]) == 0
    out = capsys.readouterr().out
    assert "1 skill(s) checked, 0 error(s)" in out

def test_main_missing_path_does_not_report_clean_run(tmp_path, capsys):
    assert main([str(tmp_path / "typo")]) == 2
    assert "0 skill(s)" not in capsys.readouterr().out

def test_main_json_valid(tmp_path, capsys):
    p = run(tmp_path, GOOD)
    main([p, "--json"])
    data = json.loads(capsys.readouterr().out)
    assert list(data) == [p]

def test_long_and_unicode_names(tmp_path):
    for bad in ("a" * 65, "UPPER", "with space", "ünïcode", "-leading"):
        p = run(tmp_path, GOOD.replace("pdf-tools", bad), name=f"s{len(bad)}.md")
        assert "bad-name" in codes(check_file(p)[0]), bad

def test_description_edges(tmp_path):
    short = GOOD.replace("Extract and merge PDF files. Use when the user asks to read, split or merge a PDF document.", "x" * 39)
    assert "short-description" in codes(check_file(run(tmp_path, short, "a.md"))[0])
    long_desc = GOOD.replace("Extract and merge PDF files. Use when the user asks to read, split or merge a PDF document.", "Use when needed. " + "x" * 1100)
    assert "long-description" in codes(check_file(run(tmp_path, long_desc, "b.md"))[0])

def test_body_length_edges(tmp_path):
    lines = "\n".join(f"line {i}" for i in range(520))
    assert "long-body" in codes(check_file(run(tmp_path, GOOD + lines, "c.md"))[0])
    assert "empty-body" in codes(check_file(run(tmp_path, "---\nname: x\ndescription: y\n---\nshort\n", "d.md"))[0])

def test_link_edges(tmp_path):
    body = GOOD + "\n[anchor](#section) [mail](mailto:a@b.c) [web](https://example.com) [dir](sub) [broken](missing.md)\n"
    (tmp_path / "guide.md").write_text("x")
    (tmp_path / "sub").mkdir()
    issues = check_file(run(tmp_path, body, "e.md"))[0]
    dead = [m for l, c, m in issues if c == "dead-link"]
    assert dead == ["Link to 'missing.md' does not exist."]

def test_duplicate_names_three_dirs(tmp_path):
    for d in ("a", "b", "c"):
        (tmp_path / d).mkdir()
        (tmp_path / d / "guide.md").write_text("x")
        (tmp_path / d / "SKILL.md").write_text(GOOD)
    res = check_tree(str(tmp_path))
    assert len(res) == 3 and all("duplicate-name" in codes(i) for i in res.values())

def test_git_dir_skipped(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "SKILL.md").write_text(GOOD)
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "guide.md").write_text("x")
    (tmp_path / "real" / "SKILL.md").write_text(GOOD)
    assert len(check_tree(str(tmp_path))) == 1

def test_huge_file_is_fine(tmp_path):
    p = run(tmp_path, GOOD + ("word " * 200000), "huge.md")
    (tmp_path / "guide.md").write_text("x")
    issues, name = check_file(p)
    assert name == "pdf-tools" and "dead-link" not in codes(issues)

def test_quoted_values_and_colons(tmp_path):
    t = GOOD.replace("description: Extract", 'description: "Extract: read, split"')
    issues = check_file(run(tmp_path, t, "q.md"))[0]
    assert "no-description" not in codes(issues)
