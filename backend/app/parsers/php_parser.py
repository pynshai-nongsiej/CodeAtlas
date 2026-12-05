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


class PhpParser(BaseTreeSitterParser):
    language = "php"
    extensions = (".php",)
    node_rules = {
        "function_definition": NodeRule("function", "name", "body"),
        "class_declaration": NodeRule("class", "name", "body"),
        "interface_declaration": NodeRule("interface", "name", "body"),
        "trait_declaration": NodeRule("trait", "name", "body"),
        "enum_declaration": NodeRule("enum", "name", "body"),
        "method_declaration": NodeRule("method", "name", "body"),
        "property_declaration": NodeRule("variable", "name", None or "body"),
        "const_declaration": NodeRule("constant", "name", None or "body"),
    }
    call_types = (
        "function_call_expression",
        "member_call_expression",
        "scoped_call_expression",
        "object_creation_expression",
    )

    def load_language(self) -> Language:
        import tree_sitter_php

        return Language(tree_sitter_php.language_php())

    def resolve_name(self, node: Node, rule: NodeRule, parent) -> str:
        if node.type in ("property_declaration", "const_declaration"):
            for child in node.named_children:
                if child.type in ("property_element", "const_element"):
                    name = child.child_by_field_name("name") or child.named_children[0] if child.named_children else None
                    if name is not None:
                        return node_text(name, self._source).lstrip("$")
        name = node.child_by_field_name("name")
        if name is None:
            for child in node.named_children:
                if child.type in ("name", "variable_name"):
                    name = child
                    break
        return collapse(node_text(name, self._source), 200) if name is not None else ""

    def is_interface_context(self, parent) -> bool:
        return parent is not None and parent.symbol_type in ("interface", "trait")

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "namespace_use_declaration":
                for clause in node.named_children:
                    if clause.type == "namespace_use_clause":
                        qualified = clause.named_children[0] if clause.named_children else None
                        module = node_text(qualified, self._source)
                        alias = None
                        if len(clause.named_children) > 1:
                            alias = node_text(clause.named_children[-1], self._source)
                        if module:
                            imports.append(
                                ImportData(
                                    module=module.lstrip("\\"),
                                    names=[module.rsplit("\\", 1)[-1]],
                                    line=node.start_point[0] + 1,
                                    alias=alias,
                                    source_text=self.source_line(node.start_point[0] + 1),
                                )
                            )
            elif node.type in ("include_expression", "require_expression", "include_once_expression", "require_once_expression"):
                for child in node.named_children:
                    if child.type in ("string", "string_literal", "encapsed_string"):
                        module = strip_quotes(node_text(child, self._source))
                        if module:
                            imports.append(
                                ImportData(
                                    module=module,
                                    line=node.start_point[0] + 1,
                                    is_relative=module.startswith("."),
                                    source_text=self.source_line(node.start_point[0] + 1),
                                )
                            )
        return imports

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        if node.type == "function_call_expression":
            function = node.child_by_field_name("function")
            text = node_text(function, self._source).lstrip("\\")
            return (text.rsplit("\\", 1)[-1], None, "call") if text else None
        if node.type == "member_call_expression":
            name = node.child_by_field_name("name")
            obj = node.child_by_field_name("object")
            return (
                node_text(name, self._source),
                collapse(node_text(obj, self._source), 160) or None,
                "call",
            )
        if node.type == "scoped_call_expression":
            name = node.child_by_field_name("name")
            scope = node.child_by_field_name("scope")
            return (
                node_text(name, self._source),
                collapse(node_text(scope, self._source), 160) or None,
                "call",
            )
        if node.type == "object_creation_expression":
            type_node = node.child_by_field_name("type")
            text = node_text(type_node, self._source).lstrip("\\")
            return (text.rsplit("\\", 1)[-1], None, "construct") if text else None
        return None

    def variable_node_types(self) -> set[str]:
        return set()

    def extract_package(self, root: Node) -> str | None:
        for node in self.walk_nodes(root):
            if node.type == "namespace_definition":
                name = node.child_by_field_name("name")
                if name is not None:
                    return node_text(name, self._source)
        return None
