"""Lightweight stdlib-only architecture guardrail tests (no Blender required).

Run: python tests/test_architecture.py
"""
import ast
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
STUDIO = ROOT / "studio"

FORBIDDEN_BLENDER_MODULES = {"bpy", "bmesh", "mathutils", "bpy_extras"}
LEAF_MODULES = ("common", "text", "net", "mastering", "voice_acting", "voice_align")
FORBIDDEN_FROM_LEAVES = {"pipeline", "server", "stage", "director", "blender"}
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]+)\)")


def _iter_imports(tree, top_level_only=False):
    """Yield imported top-level module names and studio-relative module names."""
    nodes = tree.body if top_level_only else ast.walk(tree)
    for node in nodes:
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node.lineno
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                if node.module:
                    yield f"studio.{node.module}", node.lineno
                else:
                    for alias in node.names:
                        yield f"studio.{alias.name}", node.lineno
            elif node.module:
                yield node.module, node.lineno


def _studio_top_level_graph():
    """Return {module_name: set(imported_studio_modules)} for top-level imports."""
    known = {p.stem for p in STUDIO.glob("*.py") if p.stem != "__init__"}
    graph = {}
    for py in sorted(STUDIO.glob("*.py")):
        if py.stem == "__init__":
            continue
        tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
        deps = set()
        for mod, _ in _iter_imports(tree, top_level_only=True):
            parts = mod.split(".")
            if parts[0] == "studio" and len(parts) >= 2 and parts[1] in known and parts[1] != py.stem:
                deps.add(parts[1])
            elif parts[0] in known and parts[0] != py.stem:
                deps.add(parts[0])
        graph[py.stem] = deps
    return graph


def _find_cycles(graph):
    """Return list of cycles found via DFS."""
    cycles = []
    state = {}  # 0=unvisited, 1=visiting, 2=done
    stack = []

    def dfs(node):
        state[node] = 1
        stack.append(node)
        for nxt in sorted(graph.get(node, ())):
            st = state.get(nxt, 0)
            if st == 1:
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
            elif st == 0:
                dfs(nxt)
        stack.pop()
        state[node] = 2

    for node in sorted(graph):
        if state.get(node, 0) == 0:
            dfs(node)
    return cycles


class TestArchitectureGuardrails(unittest.TestCase):
    def test_bpy_isolation(self):
        offenders = []
        for py in sorted(STUDIO.glob("*.py")):
            tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
            for mod, lineno in _iter_imports(tree, top_level_only=False):
                root_pkg = mod.split(".")[0]
                if root_pkg in FORBIDDEN_BLENDER_MODULES:
                    offenders.append(f"studio/{py.name}:{lineno} imports {mod}")
        self.assertEqual(offenders, [], "Blender imports found outside studio/blender/:\n" + "\n".join(offenders))

    def test_no_top_level_cycles(self):
        graph = _studio_top_level_graph()
        cycles = _find_cycles(graph)
        formatted = [" -> ".join(c) for c in cycles]
        self.assertEqual(formatted, [], "Top-level circular imports detected:\n" + "\n".join(formatted))

    def test_leaf_module_boundaries(self):
        offenders = []
        for name in LEAF_MODULES:
            py = STUDIO / f"{name}.py"
            if not py.is_file():
                continue
            tree = ast.parse(py.read_text(encoding="utf-8-sig"), filename=str(py))
            for mod, lineno in _iter_imports(tree, top_level_only=False):
                parts = mod.split(".")
                target = parts[1] if parts[0] == "studio" and len(parts) >= 2 else parts[0]
                if target in FORBIDDEN_FROM_LEAVES:
                    offenders.append(f"studio/{py.name}:{lineno} imports forbidden {mod}")
        self.assertEqual(offenders, [], "Leaf module boundary violations:\n" + "\n".join(offenders))

    def test_markdown_internal_links(self):
        broken = []
        skip_dirs = {"runtime", "projects", ".git", "node_modules", "artifacts"}
        md_files = []
        for p in sorted(ROOT.rglob("*.md")):
            if set(p.parts) & skip_dirs:
                continue
            md_files.append(p)
        for md in md_files:
            text = md.read_text(encoding="utf-8", errors="replace")
            for m in LINK_RE.finditer(text):
                target = m.group(2).strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = target.split("#", 1)[0].split(" ", 1)[0]
                if not target_path:
                    continue
                resolved = (md.parent / target_path).resolve()
                if not resolved.exists():
                    line = text[:m.start()].count("\n") + 1
                    broken.append(f"{md.relative_to(ROOT)}:{line} -> {target}")
        self.assertEqual(broken, [], "Broken internal markdown links:\n" + "\n".join(broken))


if __name__ == "__main__":
    unittest.main(verbosity=2)
