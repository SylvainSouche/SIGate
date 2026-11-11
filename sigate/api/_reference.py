"""
Builds api/reference.md, the reference of everything a third party can call,
from the source itself (docstrings and signatures read with `ast`, so nothing
is imported and QGIS is not needed):

    python3 -m sigate.api._reference          # rewrite api/reference.md
    python3 -m sigate.api._reference --check  # exit 1 if it is out of date

A test fails when the file is stale; `make api-docs` rewrites it.
"""

import ast
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
PACKAGE_ROOT = HERE.parent
OUTPUT = HERE / "reference.md"

# The packages in the reference, in reading order, with a one-line role.
PACKAGES = (
    (
        "api",
        "sigate.api",
        "Browse connections, list layers, query and export features, browse file "
        "listings, download, build the strings QGIS opens a layer with. No QGIS, "
        "no Qt: usable from a script or the command line.",
    ),
    (
        "controllers",
        "sigate.controllers",
        "The state of a browsing session on one layer or one listing (filter, "
        "pages, search, what to add): what the tabs do, without any widget. No "
        "QGIS, no Qt.",
    ),
    (
        "qgis_adapter",
        "sigate.qgis_adapter",
        "Turns the API's answers into QGIS objects (layers in the project, canvas "
        "extent, QGIS network, layer groups). Import it only inside QGIS.",
    ),
)

# Helper modules whose functions are public although not re-exported.
MODULES = (
    (
        "api",
        "uris",
        "sigate.api.uris",
        "The connection strings QGIS's own providers take, built without QGIS.",
    ),
    (
        "api",
        "filters",
        "sigate.api.filters",
        "The filter tokens SIGate adds ($geom, @map_extent) and how they resolve.",
    ),
)

INTRO = """\
# SIGate API reference

Generated from the source by `python3 -m sigate.api._reference` (`make api-docs`
in the repository): do not edit by hand. The guide with worked examples is
`docs/api.md`; this file lists every public name with its signature and
documentation. Print it from the command line with `python3 -m sigate.api reference`.

API version: **{version}**. Names listed here only grow within a version.
"""


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf8"))


def _exports(package_dir: Path) -> List[str]:
    """The names in the package's __all__."""
    for node in _parse(package_dir / "__init__.py").body:
        if isinstance(node, ast.Assign) and any(
            getattr(t, "id", None) == "__all__" for t in node.targets
        ):
            return [ast.literal_eval(e) for e in node.value.elts]
    return []


def _definitions(package_dir: Path) -> Dict[str, Tuple[ast.AST, Path]]:
    """Every top-level class and function of the package's modules."""
    found: Dict[str, Tuple[ast.AST, Path]] = {}
    for path in sorted(package_dir.glob("*.py")):
        if path.name.startswith("_") and path.name != "__init__.py":
            continue
        for node in _parse(path).body:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
                found.setdefault(node.name, (node, path))
    return found


def _signature(fn: ast.FunctionDef, drop_self: bool = True) -> str:
    args = ast.unparse(fn.args)
    if drop_self:
        for lead in ("self, ", "cls, "):
            if args.startswith(lead):
                args = args[len(lead) :]
        if args in ("self", "cls"):
            args = ""
    returns = f" -> {ast.unparse(fn.returns)}" if fn.returns else ""
    return f"{fn.name}({args}){returns}"


def _is_property(fn: ast.FunctionDef) -> bool:
    return any(
        ast.unparse(d) in ("property", "cached_property") for d in fn.decorator_list
    )


def _is_dataclass(cls: ast.ClassDef) -> bool:
    return any("dataclass" in ast.unparse(d) for d in cls.decorator_list)


def _doc(node: ast.AST) -> str:
    return (ast.get_docstring(node) or "").strip()


def _fields(cls: ast.ClassDef, lines: Optional[List[str]] = None) -> List[str]:
    """`name: type = default` per public field, with the comment written on
    the field's own line, when there is one."""
    out = []
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
            if name.startswith("_"):
                continue
            default = f" = {ast.unparse(node.value)}" if node.value is not None else ""
            text = f"{name}: {ast.unparse(node.annotation)}{default}"
            if lines is not None:
                code = lines[node.end_lineno - 1]
                if "#" in code:
                    text += "  # " + code.split("#", 1)[1].strip()
            out.append(text)
    return out


def _init(cls: ast.ClassDef) -> Optional[ast.FunctionDef]:
    for node in cls.body:
        if isinstance(node, ast.FunctionDef) and node.name == "__init__":
            return node
    return None


def _render_class(name: str, cls: ast.ClassDef, source: List[str]) -> List[str]:
    init = _init(cls)
    if init is not None:
        sig = _signature(init)[len("__init__") :]
    elif _is_dataclass(cls):
        sig = ""  # its fields are listed below
    else:
        sig = "()"
    lines = [f"### class `{name}{sig}`", ""]
    if _doc(cls):
        lines += [_doc(cls), ""]
    fields = _fields(cls, source) if _is_dataclass(cls) else []
    if fields:
        lines += ["Fields:", ""] + [f"- `{f}`" for f in fields] + [""]
    members = [
        n
        for n in cls.body
        if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
    ]
    for fn in members:
        kind = "property" if _is_property(fn) else "method"
        lines += [f"#### {kind} `{name}.{_signature(fn)}`", ""]
        if _doc(fn):
            lines += [_doc(fn), ""]
    return lines


def _render_function(fn: ast.FunctionDef) -> List[str]:
    lines = [f"### `{_signature(fn, drop_self=False)}`", ""]
    if _doc(fn):
        lines += [_doc(fn), ""]
    return lines


def _version() -> str:
    for node in _parse(HERE / "models.py").body:
        if (
            isinstance(node, ast.Assign)
            and getattr(node.targets[0], "id", "") == "API_VERSION"
        ):
            return str(ast.literal_eval(node.value))
    return "?"


def build() -> str:
    out = [INTRO.format(version=_version())]
    for folder, dotted, role in PACKAGES:
        package_dir = PACKAGE_ROOT / folder
        defs = _definitions(package_dir)
        names = _exports(package_dir)
        out += [f"## {dotted}", "", role, ""]
        classes = [
            n for n in names if isinstance(defs.get(n, (None,))[0], ast.ClassDef)
        ]
        functions = [
            n for n in names if isinstance(defs.get(n, (None,))[0], ast.FunctionDef)
        ]
        for name in classes:
            out += _render_class(
                name,
                defs[name][0],
                defs[name][1].read_text(encoding="utf8").split("\n"),
            )
        for name in functions:
            out += _render_function(defs[name][0])
    for folder, module, dotted, role in MODULES:
        path = PACKAGE_ROOT / folder / f"{module}.py"
        out += [f"## {dotted}", "", role, ""]
        for node in _parse(path).body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                out += _render_function(node)
    return "\n".join(out).rstrip("\n") + "\n"


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = build()
    if "--check" in argv:
        current = OUTPUT.read_text(encoding="utf8") if OUTPUT.exists() else ""
        if current != text:
            print(
                "api/reference.md is out of date: run `make api-docs`", file=sys.stderr
            )
            return 1
        return 0
    OUTPUT.write_text(text, encoding="utf8")
    print(f"wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
