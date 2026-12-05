from __future__ import annotations

from tree_sitter import Language, Node

from app.parsers.base import (
    BaseTreeSitterParser,
    ImportData,
    NodeRule,
    collapse,
    node_text,
)


class CSharpParser(BaseTreeSitterParser):
    language = "csharp"
    extensions = (".cs",)
    node_rules = {
        "class_declaration": NodeRule("class", "name", "body"),
        "interface_declaration": NodeRule("interface", "name", "body"),
        "struct_declaration": NodeRule("struct", "name", "body"),
        "record_declaration": NodeRule("class", "name", "body"),
        "record_struct_declaration": NodeRule("struct", "name", "body"),
        "enum_declaration": NodeRule("enum", "name", "body"),
        "namespace_declaration": NodeRule("module", "name", "body"),
        "method_declaration": NodeRule("method", "name", "body"),
        "constructor_declaration": NodeRule("constructor", "name", "body"),
        "property_declaration": NodeRule("variable", "name", "accessors"),
        "delegate_declaration": NodeRule("type", "name", None or "type"),
        "event_declaration": NodeRule("variable", "name", None or "type"),
    }
    call_types = ("invocation_expression", "object_creation_expression")

    def load_language(self) -> Language:
        import tree_sitter_c_sharp

        return Language(tree_sitter_c_sharp.language())

    def is_interface_context(self, parent) -> bool:
        return parent is not None and parent.symbol_type == "interface"

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "using_directive":
                text = node_text(node, self._source)
                cleaned = (
                    text.replace("global ", "")
                    .replace("using ", "")
                    .replace("static ", "")
                    .replace(";", "")
                    .strip()
                )
                if "=" in cleaned:
                    cleaned = cleaned.split("=", 1)[1].strip()
                if cleaned:
                    imports.append(
                        ImportData(
                            module=cleaned,
                            line=node.start_point[0] + 1,
                            alias=text.split("=")[0].replace("using", "").strip()
                            if "=" in text
                            else None,
                            source_text=self.source_line(node.start_point[0] + 1),
                        )
                    )
        return imports

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        found = node.child_by_field_name("returns")
        return collapse(node_text(found, self._source), 160) if found else None

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        if node.type == "object_creation_expression":
            type_node = node.child_by_field_name("type")
            text = node_text(type_node, self._source)
            return (text.rsplit(".", 1)[-1], None, "construct") if text else None
        function = node.child_by_field_name("function")
        if function is None:
            return None
        if function.type == "identifier":
            return node_text(function, self._source), None, "call"
        if function.type == "member_access_expression":
            name = function.child_by_field_name("name")
            expression = function.child_by_field_name("expression")
            return (
                node_text(name, self._source),
                collapse(node_text(expression, self._source), 160) or None,
                "call",
            )
        text = node_text(function, self._source)
        return (text.rsplit(".", 1)[-1], None, "call") if text else None

    def variable_node_types(self) -> set[str]:
        return {"field_declaration"}

    def extract_variables(self, node: Node):
        results = []
        for child in node.named_children:
            if child.type == "variable_declaration":
                type_node = child.child_by_field_name("type")
                for declarator in child.named_children:
                    if declarator.type != "variable_declarator":
                        continue
                    name = declarator.child_by_field_name("name")
                    value = declarator.child_by_field_name("initializer")
                    if name is not None:
                        results.append(
                            (
                                node_text(name, self._source),
                                node_text(type_node, self._source) if type_node else None,
                                node.start_point[0] + 1,
                                node.end_point[0] + 1,
                                node.start_point[1],
                                node.end_point[1],
                                node_text(value, self._source) if value else None,
                            )
                        )
        return results

    def extract_package(self, root: Node) -> str | None:
        for node in self.walk_nodes(root):
            if node.type == "namespace_declaration":
                name = node.child_by_field_name("name")
                if name is not None:
                    return node_text(name, self._source)
        return None
