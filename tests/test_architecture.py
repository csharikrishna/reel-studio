"""Lightweight stdlib-only architecture guardrail tests (no Blender required).

Run: python tests/test_architecture.py
"""
import ast
import pathlib
import re
import tempfile
import unittest
from urllib.parse import unquote

ROOT = pathlib.Path(__file__).resolve().parent.parent
STUDIO = ROOT / "studio"

FORBIDDEN_BLENDER_MODULES = {"bpy", "bmesh", "mathutils", "bpy_extras"}
LEAF_MODULES = ("common", "text", "net", "mastering", "voice_acting", "voice_align")
FORBIDDEN_FROM_LEAVES = {"pipeline", "server", "stage", "director", "blender"}
DOMAIN_VALIDATION_MODULES = ("director_checks",)
FORBIDDEN_FROM_DOMAIN_VALIDATION = {"pipeline", "server", "director", "blender", "brains", "voice"}

# Known legacy full-graph strongly connected components (masked by lazy imports).
# Any NEW SCC or expansion of an existing SCC fails test_lazy_cycle_allowlist.
KNOWN_LEGACY_LAZY_SCCS = {
    frozenset({"studio.ai", "studio.hardware", "studio.install", "studio.little"}),
    frozenset({"studio.blender.extra", "studio.blender.scene"}),
    frozenset({
        "studio.dialogue",
        "studio.library",
        "studio.parts",
        "studio.plan",
        "studio.stage",
        "studio.voice",
        "studio.voice_acting",
    }),
}

SKIP_DIRS = {"__pycache__", "runtime", "projects", ".git", "node_modules", "artifacts"}
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
INLINE_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
REF_DEF_RE = re.compile(r"^\s*\[([^\]]+)\]:\s*(\S+)")
REF_USE_RE = re.compile(r"!?\[([^\]]+)\]\[([^\]]*)\]")
REF_SHORTCUT_RE = re.compile(r"(?<!\])!?\[([^\]]+)\](?!\s*(?:\(|\[))")
HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")


def _iter_py_files(base: pathlib.Path, exclude_parts=()):
    excl = set(exclude_parts)
    for p in sorted(base.rglob("*.py")):
        rel_parts = set(p.relative_to(base).parts)
        if rel_parts & SKIP_DIRS or rel_parts & excl:
            continue
        yield p


def _module_name(py: pathlib.Path, pkg_root: pathlib.Path, pkg_prefix: str = "studio") -> str:
    rel = py.relative_to(pkg_root).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join([pkg_prefix] + parts) if parts else pkg_prefix


def _raw_imports(tree: ast.Module):
    """Yield (kind, module, names, level, lineno, is_top_level) for every import statement."""
    def walk_node(node, is_top):
        if isinstance(node, ast.Import):
            yield ("import", None, [a.name for a in node.names], 0, node.lineno, is_top)
            return
        if isinstance(node, ast.ImportFrom):
            yield ("from", node.module, [a.name for a in node.names], node.level, node.lineno, is_top)
            return
        # Class-body imports execute at module import time; only function/method bodies are lazy.
        next_top = is_top and not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        for child in ast.iter_child_nodes(node):
            yield from walk_node(child, next_top)

    for stmt in tree.body:
        yield from walk_node(stmt, True)


def build_import_graph(pkg_root: pathlib.Path, pkg_prefix: str = "studio"):
    """Build (known, top_adj, full_adj, edge_meta) across all .py files under pkg_root."""
    py_files = list(_iter_py_files(pkg_root))
    known = {_module_name(p, pkg_root, pkg_prefix): p for p in py_files}
    known_short = {}
    for full in known:
        parts = full.split(".")
        if len(parts) >= 2:
            known_short.setdefault(".".join(parts[1:]), full)

    top_adj = {m: set() for m in known}
    full_adj = {m: set() for m in known}
    edge_meta = {}  # (src, dst) -> (rel_path, lineno, scope_label, raw_spec)

    for current, py in known.items():
        tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
        pkg_parts = current.split(".")[:-1] if py.name != "__init__.py" else current.split(".")
        rel_file = py.relative_to(pkg_root).as_posix()
        for kind, mod, names, level, lineno, is_top in _raw_imports(tree):
            targets = []
            if kind == "import":
                for name in names:
                    if name in known:
                        targets.append((name, name))
                    elif f"{pkg_prefix}.{name}" in known:
                        targets.append((f"{pkg_prefix}.{name}", name))
                    elif name in known_short:
                        targets.append((known_short[name], name))
            else:
                if level > 0:
                    trim = max(0, len(pkg_parts) - (level - 1))
                    base = pkg_parts[:trim]
                    if mod:
                        cand = ".".join(base + mod.split("."))
                        if cand in known:
                            targets.append((cand, f"{'.' * level}{mod}"))
                        else:
                            for n in names:
                                c2 = f"{cand}.{n}"
                                if c2 in known:
                                    targets.append((c2, f"from {'.' * level}{mod} import {n}"))
                    else:
                        for n in names:
                            cand = ".".join(base + [n])
                            if cand in known:
                                targets.append((cand, f"from {'.' * level} import {n}"))
                elif mod:
                    if mod in known:
                        targets.append((mod, mod))
                    elif f"{pkg_prefix}.{mod}" in known:
                        targets.append((f"{pkg_prefix}.{mod}", mod))
                    elif mod in known_short:
                        targets.append((known_short[mod], mod))
                    for n in names:
                        for prefix in (mod, f"{pkg_prefix}.{mod}", known_short.get(mod, "")):
                            if prefix and f"{prefix}.{n}" in known:
                                targets.append((f"{prefix}.{n}", f"from {mod} import {n}"))
                                break
            scope = "top-level" if is_top else "lazy"
            for tgt, spec in targets:
                if tgt == current:
                    continue
                full_adj[current].add(tgt)
                if is_top:
                    top_adj[current].add(tgt)
                prev = edge_meta.get((current, tgt))
                if prev is None or (prev[2] == "lazy" and scope == "top-level"):
                    edge_meta[(current, tgt)] = (f"{pkg_prefix}/{rel_file}", lineno, scope, spec)
    return known, top_adj, full_adj, edge_meta


def find_sccs(nodes, adj):
    """Return sorted list of strongly connected components with len > 1 (Tarjan)."""
    idx = [0]
    stack = []
    on = set()
    indices = {}
    low = {}
    sccs = []

    def strong(v):
        indices[v] = low[v] = idx[0]
        idx[0] += 1
        stack.append(v)
        on.add(v)
        for w in sorted(adj.get(v, ())):
            if w not in indices:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], indices[w])
        if low[v] == indices[v]:
            comp = []
            while True:
                w = stack.pop()
                on.remove(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                sccs.append(frozenset(comp))

    for v in sorted(nodes):
        if v not in indices:
            strong(v)
    return sorted(sccs, key=lambda s: tuple(sorted(s)))


def check_bpy_isolation(pkg_root: pathlib.Path, pkg_prefix: str = "studio"):
    """Return violation messages for Blender imports outside <pkg_root>/blender/."""
    offenders = []
    for py in _iter_py_files(pkg_root, exclude_parts=("blender",)):
        tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
        rel_file = py.relative_to(pkg_root).as_posix()
        for kind, mod, names, level, lineno, is_top in _raw_imports(tree):
            scope = "top-level" if is_top else "lazy"
            candidates = names if kind == "import" else ([mod] if mod else [])
            for cand in candidates:
                if cand and cand.split(".")[0] in FORBIDDEN_BLENDER_MODULES:
                    offenders.append(f"{pkg_prefix}/{rel_file}:{lineno} [{scope}] imports {cand}")
    return offenders


def _slugify(text: str) -> str:
    """GitHub-style heading slug."""
    s = re.sub(r"<[^>]+>", "", text)
    s = INLINE_LINK_RE.sub(lambda m: m.group(0).split("]")[0].lstrip("!["), s)
    s = s.replace("`", "").strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "-", s)
    return re.sub(r"-+", "-", s).strip("-")


def _normalize_reference_label(label: str) -> str:
    """Normalize Markdown reference labels (case-insensitive, collapsed whitespace)."""
    return " ".join(label.split()).casefold()


def _strip_code_fences_and_extract(md_text: str):
    """Return (headings_set, links_list, undefined_refs), skipping code blocks and inline code."""
    headings = set()
    seen_counts = {}
    links = []
    ref_defs = {}
    ref_uses = []
    shortcut_uses = []
    in_fence = None
    for lineno, line in enumerate(md_text.splitlines(), 1):
        fm = FENCE_RE.match(line)
        if fm:
            marker = fm.group(1)[0]
            if in_fence is None:
                in_fence = marker
            elif marker == in_fence:
                in_fence = None
            continue
        if in_fence is not None:
            continue

        hm = HEADING_RE.match(line)
        if hm:
            slug = _slugify(hm.group(1))
            if slug:
                cnt = seen_counts.get(slug, 0)
                seen_counts[slug] = cnt + 1
                headings.add(slug if cnt == 0 else f"{slug}-{cnt}")

        cleaned = INLINE_CODE_RE.sub("", line)
        for m in INLINE_LINK_RE.finditer(cleaned):
            links.append((lineno, m.group(1).strip()))

        rm = REF_DEF_RE.match(cleaned)
        if rm:
            label = _normalize_reference_label(rm.group(1))
            # CommonMark uses the first definition when labels are duplicated.
            ref_defs.setdefault(label, rm.group(2).strip())
            continue

        for um in REF_USE_RE.finditer(cleaned):
            # For [text][id], use id. For collapsed [text][], use text.
            text_label, explicit_label = um.group(1), um.group(2)
            ref_uses.append((lineno, _normalize_reference_label(explicit_label or text_label)))

        for sm in REF_SHORTCUT_RE.finditer(cleaned):
            # A shortcut is a link only if its label has a matching definition.
            shortcut_uses.append((lineno, _normalize_reference_label(sm.group(1))))

    undefined_refs = []
    for lineno, label in ref_uses:
        target = ref_defs.get(label)
        if target is None:
            undefined_refs.append((lineno, label))
        else:
            links.append((lineno, target))

    # Without a definition, [bracketed text] is ordinary prose, not a broken link.
    for lineno, label in shortcut_uses:
        target = ref_defs.get(label)
        if target is not None:
            links.append((lineno, target))

    return headings, links, undefined_refs


def check_markdown_links(root: pathlib.Path):
    """Check relative inline/image/ref links, undefined ref usages, and heading fragments under root."""
    md_files = [p for p in sorted(root.rglob("*.md")) if not (set(p.relative_to(root).parts) & SKIP_DIRS)]
    cache = {}
    for md in md_files:
        cache[md.resolve()] = _strip_code_fences_and_extract(md.read_text(encoding="utf-8", errors="replace"))

    broken = []
    for md in md_files:
        _, links, undefined_refs = cache[md.resolve()]
        rel_md = md.relative_to(root).as_posix()
        for lineno, lbl in undefined_refs:
            broken.append(f"{rel_md}:{lineno} -> undefined reference link '[{lbl}]'")
        for lineno, raw_target in links:
            target = raw_target.strip("<>").split(" ", 1)[0]
            if not target or target.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            if "#" in target:
                path_part, frag = target.split("#", 1)
            else:
                path_part, frag = target, None
            path_part = unquote(path_part)
            frag = unquote(frag) if frag else None

            if not path_part:
                target_file = md.resolve()
            else:
                target_file = (md.parent / path_part).resolve()
                if not target_file.exists():
                    broken.append(f"{rel_md}:{lineno} -> broken target '{raw_target}'")
                    continue

            if frag and target_file.is_file() and target_file.suffix.lower() == ".md":
                if target_file not in cache:
                    cache[target_file] = _strip_code_fences_and_extract(
                        target_file.read_text(encoding="utf-8", errors="replace")
                    )
                target_headings, _, _ = cache[target_file]
                if frag.lower() not in target_headings:
                    broken.append(f"{rel_md}:{lineno} -> broken heading fragment '{raw_target}' (slug '{frag.lower()}' not found)")
    return broken


def _format_scc(scc, edge_meta):
    members = sorted(scc)
    edges = []
    for src in members:
        for dst in members:
            if src != dst and (src, dst) in edge_meta:
                fp, ln, scope, spec = edge_meta[(src, dst)]
                edges.append(f"    {fp}:{ln} [{scope}] {src} -> {dst} ({spec})")
    return f"SCC ({len(members)} modules): {', '.join(members)}\n" + "\n".join(edges)


def check_no_hardcoded_film_names(studio_root: pathlib.Path, parts_root: pathlib.Path):
    """Fail if any module in studio/ compares or branches on a specific parts/ film name literal."""
    film_names = set()
    if parts_root.is_dir():
        for py in sorted(parts_root.rglob("*.py")):
            if py.name.startswith("_") or set(py.relative_to(parts_root).parts) & SKIP_DIRS:
                continue
            try:
                tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
            except (SyntaxError, OSError):
                continue
            for node in tree.body:
                if (isinstance(node, ast.Assign) and len(node.targets) == 1
                        and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "KIND"):
                    try:
                        if ast.literal_eval(node.value) == "film":
                            film_names.add(py.stem)
                    except ValueError:
                        pass
    if not film_names:
        return []
    offenders = []
    for py in _iter_py_files(studio_root):
        tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
        rel_file = py.relative_to(studio_root).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in film_names:
                offenders.append(f"studio/{rel_file}:{node.lineno} references film name literal {node.value!r}")
    return offenders


class TestArchitectureGuardrails(unittest.TestCase):
    def test_bpy_isolation(self):
        offenders = check_bpy_isolation(STUDIO, "studio")
        self.assertEqual(offenders, [], "Blender imports found outside studio/blender/:\n" + "\n".join(offenders))

    def test_no_top_level_cycles(self):
        known, top_adj, _, edge_meta = build_import_graph(STUDIO, "studio")
        sccs = find_sccs(known.keys(), top_adj)
        details = "\n".join(_format_scc(s, edge_meta) for s in sccs)
        self.assertEqual(sccs, [], "Top-level circular imports detected:\n" + details)

    def test_lazy_cycle_allowlist(self):
        known, _, full_adj, edge_meta = build_import_graph(STUDIO, "studio")
        actual = set(find_sccs(known.keys(), full_adj))
        unexpected = sorted(actual - KNOWN_LEGACY_LAZY_SCCS, key=lambda s: tuple(sorted(s)))
        if unexpected:
            details = "\n".join(_format_scc(s, edge_meta) for s in unexpected)
            self.fail("New or expanded lazy circular import SCC(s) detected:\n" + details)

    def test_leaf_module_boundaries(self):
        offenders = []
        for name in LEAF_MODULES:
            py = STUDIO / f"{name}.py"
            if not py.is_file():
                continue
            tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
            for kind, mod, names, level, lineno, is_top in _raw_imports(tree):
                scope = "top-level" if is_top else "lazy"
                specs = names if kind == "import" else ([mod] if mod else list(names))
                for spec in specs:
                    if not spec:
                        continue
                    parts = spec.split(".")
                    target = parts[1] if parts[0] == "studio" and len(parts) >= 2 else parts[0]
                    if target in FORBIDDEN_FROM_LEAVES:
                        offenders.append(f"studio/{py.name}:{lineno} [{scope}] imports forbidden '{spec}'")
        self.assertEqual(offenders, [], "Leaf module boundary violations:\n" + "\n".join(offenders))

    def test_domain_validation_boundaries(self):
        offenders = []
        for name in DOMAIN_VALIDATION_MODULES:
            py = STUDIO / f"{name}.py"
            if not py.is_file():
                continue
            tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
            for kind, mod, names, level, lineno, is_top in _raw_imports(tree):
                scope = "top-level" if is_top else "lazy"
                specs = names if kind == "import" else ([mod] if mod else list(names))
                for spec in specs:
                    if not spec:
                        continue
                    parts = spec.split(".")
                    target = parts[1] if parts[0] == "studio" and len(parts) >= 2 else parts[0]
                    if target in FORBIDDEN_FROM_DOMAIN_VALIDATION:
                        offenders.append(f"studio/{py.name}:{lineno} [{scope}] imports forbidden '{spec}'")
        self.assertEqual(offenders, [], "Domain validation boundary violations:\n" + "\n".join(offenders))

    def test_no_hardcoded_film_names_in_studio(self):
        offenders = check_no_hardcoded_film_names(STUDIO, ROOT / "parts")
        self.assertEqual(offenders, [], "Hardcoded film names in studio/:\n" + "\n".join(offenders))

    def test_markdown_internal_links(self):
        broken = check_markdown_links(ROOT)
        self.assertEqual(broken, [], "Broken internal markdown links:\n" + "\n".join(broken))


class TestArchitectureGuardrailFixtures(unittest.TestCase):
    def test_fixture_two_module_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = pathlib.Path(tmp) / "pkg"
            pkg.mkdir()
            (pkg / "a.py").write_text("from . import b\n", encoding="utf-8")
            (pkg / "b.py").write_text("from . import a\n", encoding="utf-8")
            known, top_adj, _, _ = build_import_graph(pkg, "pkg")
            self.assertEqual(find_sccs(known, top_adj), [frozenset({"pkg.a", "pkg.b"})])

    def test_fixture_three_module_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = pathlib.Path(tmp) / "pkg"
            pkg.mkdir()
            (pkg / "a.py").write_text("import pkg.b\n", encoding="utf-8")
            (pkg / "b.py").write_text("from pkg import c\n", encoding="utf-8")
            (pkg / "c.py").write_text("from .a import x\n", encoding="utf-8")
            known, top_adj, _, _ = build_import_graph(pkg, "pkg")
            self.assertEqual(find_sccs(known, top_adj), [frozenset({"pkg.a", "pkg.b", "pkg.c"})])

    def test_fixture_nested_package_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = pathlib.Path(tmp) / "pkg"
            sub = pkg / "sub"
            sub.mkdir(parents=True)
            (pkg / "top.py").write_text("from .sub import leaf\n", encoding="utf-8")
            (sub / "leaf.py").write_text("from .. import top\n", encoding="utf-8")
            known, top_adj, _, _ = build_import_graph(pkg, "pkg")
            self.assertEqual(find_sccs(known, top_adj), [frozenset({"pkg.sub.leaf", "pkg.top"})])

    def test_fixture_acyclic_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = pathlib.Path(tmp) / "pkg"
            pkg.mkdir()
            (pkg / "core.py").write_text("VALUE = 1\n", encoding="utf-8")
            (pkg / "app.py").write_text("from .core import VALUE\n", encoding="utf-8")
            known, top_adj, full_adj, _ = build_import_graph(pkg, "pkg")
            self.assertEqual(find_sccs(known, top_adj), [])
            self.assertEqual(find_sccs(known, full_adj), [])

    def test_fixture_markdown_broken_file_and_fragment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "guide.md").write_text("# Good Heading\n\nSee [missing](nope.md) and [bad](#no-such-heading).\n", encoding="utf-8")
            broken = check_markdown_links(root)
            self.assertEqual(len(broken), 2)
            self.assertTrue(any("nope.md" in b for b in broken))
            self.assertTrue(any("#no-such-heading" in b for b in broken))

    def test_fixture_markdown_ignores_code_blocks_and_inline_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "guide.md").write_text(
                "# Real Heading\n\n"
                "Inline `[fake](missing.md)` is ignored.\n\n"
                "```markdown\n[also-fake](nope.md)\n```\n\n"
                "Valid [self](#real-heading) and ![img](missing.png) caught? No, only real link checked below.\n",
                encoding="utf-8",
            )
            broken = check_markdown_links(root)
            self.assertEqual(len(broken), 1)
            self.assertIn("missing.png", broken[0])

    def test_fixture_recursive_bpy_violation(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = pathlib.Path(tmp) / "studio"
            (pkg / "nested").mkdir(parents=True)
            (pkg / "blender").mkdir(parents=True)
            (pkg / "blender" / "ok.py").write_text("import bpy\n", encoding="utf-8")
            (pkg / "nested" / "bad.py").write_text("def f():\n    import mathutils\n", encoding="utf-8")
            offenders = check_bpy_isolation(pkg, "studio")
            self.assertEqual(len(offenders), 1)
            self.assertIn("studio/nested/bad.py:2 [lazy] imports mathutils", offenders[0])

    def test_fixture_class_body_import_is_top_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = pathlib.Path(tmp) / "pkg"
            pkg.mkdir()
            (pkg / "a.py").write_text("class A:\n    from . import b\n", encoding="utf-8")
            (pkg / "b.py").write_text("from . import a\n", encoding="utf-8")
            known, top_adj, _, _ = build_import_graph(pkg, "pkg")
            self.assertEqual(find_sccs(known, top_adj), [frozenset({"pkg.a", "pkg.b"})])

    def test_fixture_full_collapsed_and_shortcut_reference_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "target.md").write_text("# Target\n", encoding="utf-8")
            (root / "guide.md").write_text(
                "# Guide\n\n"
                "Full [this][missing-ref] and collapsed [missing collapsed][].\n"
                "Broken destination [this][broken target].\n"
                "Valid [case check][  GUIDE   LINK ] and [guide link][].\n"
                "Shortcut [guide link] and [broken shortcut]. Ordinary [bracketed text].\n\n"
                "[Guide Link]: target.md\n"
                "[Broken Target]: missing-target.md\n"
                "[Broken Shortcut]: missing-shortcut.md\n",
                encoding="utf-8",
            )
            broken = check_markdown_links(root)
            self.assertEqual(len(broken), 4, broken)
            self.assertTrue(any("missing-ref" in item for item in broken), broken)
            self.assertTrue(any("missing collapsed" in item for item in broken), broken)
            self.assertEqual(sum("missing-target.md" in item for item in broken), 1, broken)
            self.assertEqual(sum("missing-shortcut.md" in item for item in broken), 1, broken)



if __name__ == "__main__":
    unittest.main(verbosity=2)
