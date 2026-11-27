from skillcheck import check_file, check_tree, parse_frontmatter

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
