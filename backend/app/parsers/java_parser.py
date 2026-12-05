from __future__ import annotations

from tree_sitter import Language, Node

from app.parsers.base import (
    BaseTreeSitterParser,
    ImportData,
    NodeRule,
    collapse,
    node_text,
)


class JavaParser(BaseTreeSitterParser):
    language = "java"
    extensions = (".java",)
    node_rules = {
        "class_declaration": NodeRule("class", "name", "body"),
        "interface_declaration": NodeRule("interface", "name", "body"),
        "enum_declaration": NodeRule("enum", "name", "body"),
        "record_declaration": NodeRule("class", "name", "body"),
        "annotation_type_declaration": NodeRule("interface", "name", "body"),
        "method_declaration": NodeRule("method", "name", "body"),
        "constructor_declaration": NodeRule("constructor", "name", "body"),
        "compact_constructor_declaration": NodeRule("constructor", "name", "body"),
        "enum_constant": NodeRule("constant", "name", None or "body"),
    }
    call_types = ("method_invocation", "object_creation_expression")

    def load_language(self) -> Language:
        import tree_sitter_java

        return Language(tree_sitter_java.language())

    def is_interface_context(self, parent) -> bool:
        return parent is not None and parent.symbol_type == "interface"

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "import_declaration":
                text = node_text(node, self._source).replace("import", "").replace(";", "").strip()
                text = text.replace("static ", "").strip()
                if text:
                    imports.append(
                        ImportData(
                            module=text,
                            line=node.start_point[0] + 1,
                            source_text=self.source_line(node.start_point[0] + 1),
                        )
                    )
        return imports

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        if node.type == "object_creation_expression":
            type_node = node.child_by_field_name("type")
            text = node_text(type_node, self._source)
            return (text.rsplit(".", 1)[-1], None, "construct") if text else None
        name = node.child_by_field_name("name")
        obj = node.child_by_field_name("object")
        if name is None:
            return None
        return (
            node_text(name, self._source),
            collapse(node_text(obj, self._source), 160) or None,
            "call",
        )

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        found = node.child_by_field_name("type")
        return collapse(node_text(found, self._source), 200) if found else None

    def variable_node_types(self) -> set[str]:
        return {"field_declaration"}

    def extract_variables(self, node: Node):
        type_node = node.child_by_field_name("type")
        results = []
        for child in node.named_children:
            if child.type == "variable_declarator":
                name = child.child_by_field_name("name")
                if name is not None:
                    results.append(
                        (
                            node_text(name, self._source),
                            node_text(type_node, self._source),
                            node.start_point[0] + 1,
                            node.end_point[0] + 1,
                            node.start_point[1],
                            node.end_point[1],
                            node_text(child.child_by_field_name("value"), self._source)
                            if child.child_by_field_name("value")
                            else None,
                        )
                    )
        return results
