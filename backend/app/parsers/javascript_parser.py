from tree_sitter import Language, Parser
import tree_sitter_javascript
import tree_sitter_typescript

_LANGUAGES = {
    ".js": Language(tree_sitter_javascript.language()),
    ".jsx": Language(tree_sitter_javascript.language()),
    ".mjs": Language(tree_sitter_javascript.language()),
    ".cjs": Language(tree_sitter_javascript.language()),
    ".ts": Language(tree_sitter_typescript.language_typescript()),
    ".tsx": Language(tree_sitter_typescript.language_tsx()),
}

def parse_javascript(source: str, extension: str) -> list[dict]:
    """Extract static imports/re-exports and literal require calls with Tree-sitter."""
    parser = Parser(_LANGUAGES.get(extension, _LANGUAGES[".ts"]))
    source_bytes=source.encode("utf-8",errors="replace")
    tree = parser.parse(source_bytes)
    if tree is None: return []
    out = []
    def children(node): return [node.child(i) for i in range(node.child_count)]
    def node_text(node): return source_bytes[node.start_byte:node.end_byte].decode("utf-8",errors="replace")
    def visit(node):
        kind=node.type
        if kind in {"import_statement", "export_statement"}:
            # Only accept the module source node, excluding unrelated strings in declarations.
            source_node = next((c for c in children(node) if c.type == "string"), None)
            if source_node:
                value = node_text(source_node).strip("'\"")
                out.append({"module": value, "line": node.start_point.row + 1, "type": "import" if kind == "import_statement" else "reference"})
        elif kind == "call_expression":
            fn = node.child_by_field_name("function")
            args = node.child_by_field_name("arguments")
            if fn and fn.type == "identifier" and node_text(fn) == "require" and args and args.named_child_count:
                arg = args.named_child(0)
                if arg and arg.type == "string":
                    out.append({"module": node_text(arg).strip("'\""), "line": node.start_point.row + 1, "type": "import"})
        for child in children(node):
            visit(child)
    visit(tree.root_node)
    return out
