"""Lint agent SKILL.md files: frontmatter, description quality, dead links, duplicate names."""
import os, re, sys, argparse, json

def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
    if not m:
        return None, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip("\"'")
    return meta, text[m.end():]

def check_file(path, root=None):
    issues = []
    text = open(path, encoding="utf-8").read()
    meta, body = parse_frontmatter(text)
    if meta is None:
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
    res = check_tree(a.path)
    errors = 0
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
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
