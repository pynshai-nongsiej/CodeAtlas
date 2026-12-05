from __future__ import annotations

from tree_sitter import Language, Node

from app.parsers.base import NodeRule, collapse, node_text
from app.parsers.c_parser import CParser


class CppParser(CParser):
    language = "cpp"
    extensions = (".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx")
    node_rules = {
        **CParser.node_rules,
        "class_specifier": NodeRule("class", "name", "body"),
        "namespace_definition": NodeRule("module", "name", "body"),
    }
    call_types = ("call_expression", "new_expression")

    def load_language(self) -> Language:
        import tree_sitter_cpp

        return Language(tree_sitter_cpp.language())

    def resolve_name(self, node: Node, rule: NodeRule, parent) -> str:
        if node.type == "function_definition":
            declarator = node.child_by_field_name("declarator")
            guard = 0
            while declarator is not None and guard < 10:
                if declarator.type == "function_declarator":
                    inner = declarator.child_by_field_name("declarator")
                    if inner is not None and inner.type == "qualified_identifier":
                        name = inner.child_by_field_name("name") or inner
                        return collapse(node_text(name, self._source), 200)
                    break
                declarator = declarator.child_by_field_name("declarator")
                guard += 1
        if node.type == "namespace_definition":
            name = node.child_by_field_name("name")
            return collapse(node_text(name, self._source), 200)
        return super().resolve_name(node, rule, parent)

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        if node.type == "new_expression":
            type_node = node.child_by_field_name("type")
            text = node_text(type_node, self._source)
            return (text.rsplit("::", 1)[-1], None, "construct") if text else None
        return super().extract_call(node)
