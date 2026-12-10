import ast

def parse_python(source: str) -> list[dict]:
    """Return statically declared imports and their source lines; never executes code."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend({"module": alias.name, "line": node.lineno, "type": "import"} for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module:
                imports.append({"module": module, "level": node.level, "line": node.lineno, "type": "import"})
            elif node.level:
                # `from . import sibling` has no node.module; alias names can still
                # resolve to local modules. Unresolvable names are omitted later.
                imports.extend({"module": alias.name, "level": node.level, "line": node.lineno, "type": "import"} for alias in node.names)
    return imports
