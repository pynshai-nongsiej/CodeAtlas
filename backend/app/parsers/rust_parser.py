from __future__ import annotations

from tree_sitter import Language, Node

from app.parsers.base import (
    BaseTreeSitterParser,
    ImportData,
    NodeRule,
    SymbolData,
    collapse,
    node_text,
    strip_quotes,
)


class RustParser(BaseTreeSitterParser):
    language = "rust"
    extensions = (".rs",)
    node_rules = {
        "function_item": NodeRule("function", "name", "body"),
        "function_signature_item": NodeRule("method", "name", "body"),
        "struct_item": NodeRule("struct", "name", "body"),
        "enum_item": NodeRule("enum", "name", "body"),
        "trait_item": NodeRule("trait", "name", "body"),
        "impl_item": NodeRule("impl", "type", "body"),
        "mod_item": NodeRule("module", "name", "body"),
        "const_item": NodeRule("constant", "name", "value"),
        "static_item": NodeRule("variable", "name", "value"),
        "type_item": NodeRule("type", "name", "type"),
        "union_item": NodeRule("struct", "name", "body"),
    }
    call_types = ("call_expression",)

    def load_language(self) -> Language:
        import tree_sitter_rust

        return Language(tree_sitter_rust.language())

    def is_interface_context(self, parent) -> bool:
        return parent is not None and parent.symbol_type == "trait"

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "use_declaration":
                argument = node.child_by_field_name("argument")
                module = node_text(argument, self._source)
                if module:
                    imports.append(
                        ImportData(
                            module=module,
                            names=[module.split("::")[-1].strip("{} ")],
                            line=node.start_point[0] + 1,
                            source_text=self.source_line(node.start_point[0] + 1),
                        )
                    )
            elif node.type == "mod_item":
                name = node.child_by_field_name("name")
                module = node_text(name, self._source)
                if module:
                    imports.append(
                        ImportData(
                            module=f"mod::{module}",
                            names=[module],
                            line=node.start_point[0] + 1,
                            is_relative=True,
                            source_text=self.source_line(node.start_point[0] + 1),
                        )
                    )
        return imports

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        function = node.child_by_field_name("function")
        if function is None:
            return None
        if function.type in ("identifier", "scoped_identifier"):
            text = node_text(function, self._source)
            name = text.rsplit("::", 1)[-1]
            return name, None, "call"
        if function.type == "field_expression":
            field = function.child_by_field_name("field")
            value = function.child_by_field_name("value")
            return (
                node_text(field, self._source),
                collapse(node_text(value, self._source), 160) or None,
                "call",
            )
        text = node_text(function, self._source)
        return (text.rsplit("::", 1)[-1], None, "call") if text else None

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        found = node.child_by_field_name("return_type")
        return collapse(node_text(found, self._source), 160) if found else None
