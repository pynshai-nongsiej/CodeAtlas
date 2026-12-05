from __future__ import annotations

from tree_sitter import Language, Node

from app.parsers.base import (
    BaseTreeSitterParser,
    ImportData,
    NodeRule,
    collapse,
    node_text,
    strip_quotes,
)


class CParser(BaseTreeSitterParser):
    language = "c"
    extensions = (".c", ".h")
    node_rules = {
        "function_definition": NodeRule("function", "declarator", "body"),
        "struct_specifier": NodeRule("struct", "name", "body"),
        "union_specifier": NodeRule("struct", "name", "body"),
        "enum_specifier": NodeRule("enum", "name", "body"),
    }
    call_types = ("call_expression",)

    def load_language(self) -> Language:
        import tree_sitter_c

        return Language(tree_sitter_c.language())

    def unwrap_declarator(self, node: Node | None) -> Node | None:
        current = node
        guard = 0
        while current is not None and guard < 12:
            if current.type in ("identifier", "field_identifier", "type_identifier"):
                return current
            direct = current.child_by_field_name("declarator")
            if direct is not None and direct is not current:
                current = direct
                guard += 1
                continue
            if current.type == "qualified_identifier":
                return current.child_by_field_name("name") or current
            found = None
            for child in current.named_children:
                if child.type in (
                    "function_declarator",
                    "pointer_declarator",
                    "reference_declarator",
                    "parenthesized_declarator",
                    "array_declarator",
                    "identifier",
                    "field_identifier",
                ):
                    found = child
                    break
            if found is None:
                return None
            current = found
            guard += 1
        return None

    def resolve_name(self, node: Node, rule: NodeRule, parent) -> str:
        if node.type == "function_definition":
            name = self.unwrap_declarator(node.child_by_field_name("declarator"))
            if name is not None:
                return node_text(name, self._source)
        name = node.child_by_field_name("name")
        if name is None and node.type in ("struct_specifier", "union_specifier", "enum_specifier"):
            parent_node = node.parent
            if parent_node is not None and parent_node.type == "type_definition":
                name = self.unwrap_declarator(parent_node.child_by_field_name("declarator"))
        if name is None:
            name = self.unwrap_declarator(node.child_by_field_name("declarator"))
        return collapse(node_text(name, self._source), 200) if name is not None else ""

    def find_function_declarator(self, node: Node) -> Node | None:
        declarator = node.child_by_field_name("declarator")
        guard = 0
        while declarator is not None and guard < 8:
            if declarator.type == "function_declarator":
                return declarator
            declarator = declarator.child_by_field_name("declarator")
            guard += 1
        return None

    def extract_parameters(self, node: Node):
        if node.type != "function_definition":
            return super().extract_parameters(node)
        declarator = self.find_function_declarator(node)
        return super().extract_parameters(declarator) if declarator is not None else []

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        found = node.child_by_field_name("type")
        return collapse(node_text(found, self._source), 160) if found else None

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "preproc_include":
                path = node.child_by_field_name("path")
                raw = node_text(path, self._source)
                module = raw.strip("<>\"\'")
                if module:
                    imports.append(
                        ImportData(
                            module=module,
                            line=node.start_point[0] + 1,
                            is_relative=raw.startswith('"'),
                            source_text=self.source_line(node.start_point[0] + 1),
                        )
                    )
        return imports

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        function = node.child_by_field_name("function")
        if function is None:
            return None
        if function.type in ("identifier", "field_identifier"):
            return node_text(function, self._source), None, "call"
        if function.type == "field_expression":
            name = function.child_by_field_name("field")
            obj = function.child_by_field_name("argument")
            return (
                node_text(name, self._source),
                collapse(node_text(obj, self._source), 160) or None,
                "call",
            )
        text = node_text(function, self._source)
        return (text.rsplit("->", 1)[-1].rsplit(".", 1)[-1], None, "call") if text else None

    def variable_node_types(self) -> set[str]:
        return {"declaration", "field_declaration"}

    def extract_variables(self, node: Node):
        type_node = node.child_by_field_name("type")
        results = []
        for child in node.named_children:
            if child.type in ("init_declarator", "variable_declarator", "identifier", "field_identifier"):
                declarator_node = (
                    child.child_by_field_name("declarator") if child.type not in ("identifier", "field_identifier") else child
                )
                if declarator_node is not None and self._contains_function_declarator(declarator_node):
                    continue
                name = self.unwrap_declarator(declarator_node)
                if name is not None:
                    value = child.child_by_field_name("value")
                    results.append(
                        (
                            node_text(name, self._source),
                            node_text(type_node, self._source),
                            node.start_point[0] + 1,
                            node.end_point[0] + 1,
                            node.start_point[1],
                            node.end_point[1],
                            node_text(value, self._source) if value is not None else None,
                        )
                    )
        return results

    def _contains_function_declarator(self, node: Node) -> bool:
        if node.type == "function_declarator":
            return True
        return any(self._contains_function_declarator(child) for child in node.named_children)


__all__ = ["CParser"]
