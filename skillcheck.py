"""Lint agent SKILL.md files: frontmatter, description quality, dead links, duplicate names."""
import os, re, sys, argparse, json

FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", re.S)
OPENS_FRONTMATTER = re.compile(r"^---\s*(?:\r?\n|$)")

def parse_frontmatter(text):
    m = FRONTMATTER.match(text)
    if not m:
        return None, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip("\"'")
    return meta, text[m.end():]

def read_text(path):
    """Decode a file as UTF-8 (BOM tolerated), or raise ValueError/OSError."""
    with open(path, "rb") as fh:
        data = fh.read()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"not valid UTF-8 (byte {exc.start})")

def check_file(path, root=None):
    issues = []
    try:
        text = read_text(path)
    except ValueError as exc:
        return [("error", "unreadable", f"{os.path.basename(path)}: {exc}; convert it to UTF-8")], None
    except OSError as exc:
        return [("error", "unreadable", f"{os.path.basename(path)}: {exc.strerror or exc}")], None
    meta, body = parse_frontmatter(text)
    if meta is None:
        if OPENS_FRONTMATTER.match(text):
            return [("error", "unterminated-frontmatter", "Frontmatter opens with --- but never closes with a --- line.")], None
        return [("error", "no-frontmatter", "Missing --- frontmatter block.")], None
    name = meta.get("name", "")
    desc = meta.get("description", "")
    if not name:
        issues.append(("error", "no-name", "Frontmatter has no 'name'."))
    elif not re.fullmatch(r"[a-z0-9][a-z0-9\-]{0,63}", name):
        issues.append(("warn", "bad-name", f"Name '{name}' should be lowercase letters, digits and hyphens (max 64)."))
    if not desc:
        issues.append(("error", "no-description", "Frontmatter has no 'description'."))
    else:
        if len(desc) < 40:
            issues.append(("warn", "short-description", "Description under 40 chars; say what it does AND when to use it."))
        if len(desc) > 1024:
            issues.append(("warn", "long-description", "Description over 1024 chars."))
        if not re.search(r"\b(use when|use this|when the user|when you|trigger)", desc, re.I):
            issues.append(("info", "no-trigger", "Description never says when to use the skill."))
    if len(body.strip()) < 50:
        issues.append(("warn", "empty-body", "Skill body is nearly empty."))
    if len(body.splitlines()) > 500:
        issues.append(("info", "long-body", "Body over 500 lines; move detail into referenced files."))
    base = os.path.dirname(path)
    for label, target in re.findall(r"\[([^\]]*)\]\(([^)\s]+)\)", body):
        if re.match(r"^(https?:|mailto:|#)", target):
            continue
        t = target.split("#")[0]
        if t and not os.path.exists(os.path.join(base, t)):
            issues.append(("error", "dead-link", f"Link to '{target}' does not exist."))
    return issues, name

def check_tree(root):
    """Check one SKILL.md file or every SKILL.md under a directory.

    Raises ValueError when the path does not exist, so a typo never looks like
    a clean run.
    """
    if os.path.isfile(root):
        issues, _ = check_file(root)
        return {root: issues}
    if not os.path.exists(root):
        raise ValueError(f"no such file or directory: {root}")
    results, names = {}, {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in {".git", "node_modules"}]
        for f in fn:
            if f.upper() == "SKILL.MD":
                p = os.path.join(dp, f)
                issues, name = check_file(p, root)
                results[p] = issues
                if name:
                    names.setdefault(name, []).append(p)
    for name, paths in names.items():
        if len(paths) > 1:
            for p in paths:
                results[p].append(("error", "duplicate-name", f"Name '{name}' also used in {len(paths) - 1} other skill(s)."))
    return results

def main(argv=None):
    ap = argparse.ArgumentParser(prog="skillcheck")
    ap.add_argument("path", nargs="?", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        res = check_tree(a.path)
    except ValueError as exc:
        sys.stderr.write(f"skillcheck: {exc}\n")
        return 2
    errors = 0
    try:
        if a.json:
            print(json.dumps({p: [dict(level=l, code=c, message=m) for l, c, m in i] for p, i in res.items()}, indent=2))
        for p, issues in sorted(res.items()):
            errors += sum(1 for l, _, _ in issues if l == "error")
            if not a.json:
                print(p if issues else f"{p}  ok")
                for l, c, m in issues:
                    print(f"  [{l}] {c}: {m}")
        if not a.json:
            print(f"{len(res)} skill(s) checked, {errors} error(s).")
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except BrokenPipeError:
            pass
        return 0
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
