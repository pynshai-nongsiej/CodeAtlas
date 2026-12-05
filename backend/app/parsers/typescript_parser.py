from __future__ import annotations

from tree_sitter import Language

from app.parsers.base import NodeRule
from app.parsers.javascript_parser import JavaScriptParser


class TypeScriptParser(JavaScriptParser):
    language = "typescript"
    extensions = (".ts", ".mts", ".cts")
    node_rules = {
        **JavaScriptParser.node_rules,
        "abstract_class_declaration": NodeRule("class", "name", "body"),
        "interface_declaration": NodeRule("interface", "name", "body"),
        "type_alias_declaration": NodeRule("type", "name", None or "value"),
        "enum_declaration": NodeRule("enum", "name", "body"),
        "function_signature": NodeRule("function", "name", "return_type"),
        "method_signature": NodeRule("method", "name", "return_type"),
        "property_signature": NodeRule("variable", "name", "type"),
    }

    def load_language(self) -> Language:
        import tree_sitter_typescript

        return Language(tree_sitter_typescript.language_typescript())

    def is_interface_context(self, parent) -> bool:
        return parent is not None and parent.symbol_type == "interface"


class TsxParser(TypeScriptParser):
    extensions = (".tsx",)

    def load_language(self) -> Language:
        import tree_sitter_typescript

        return Language(tree_sitter_typescript.language_tsx())
