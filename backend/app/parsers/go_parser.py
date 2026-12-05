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


class GoParser(BaseTreeSitterParser):
    language = "go"
    extensions = (".go",)
    node_rules = {
        "function_declaration": NodeRule("function", "name", "body"),
        "method_declaration": NodeRule("method", "name", "body"),
        "type_spec": NodeRule("type", "name", "type"),
    }
    call_types = ("call_expression",)

    def load_language(self) -> Language:
        import tree_sitter_go

        return Language(tree_sitter_go.language())

    def _build_symbol(self, node, rule, parent, parent_key, extra):
        symbol = super()._build_symbol(node, rule, parent, parent_key, extra)
        if node.type == "type_spec":
            type_node = node.child_by_field_name("type")
            if type_node is not None:
                if type_node.type == "struct_type":
                    symbol.symbol_type = "struct"
                elif type_node.type == "interface_type":
                    symbol.symbol_type = "interface"
                else:
                    symbol.symbol_type = "type"
        if node.type == "method_declaration":
            receiver = node.child_by_field_name("receiver")
            receiver_type = None
            if receiver is not None:
                for child in receiver.named_children:
                    type_node = child.child_by_field_name("type")
                    if type_node is not None:
                        receiver_type = node_text(type_node, self._source).lstrip("*")
                        break
            if receiver_type:
                symbol.metadata["receiver"] = receiver_type
                symbol.qualified_name = f"{receiver_type}.{symbol.name}"
        return symbol

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "import_spec":
                path = node.child_by_field_name("path")
                module = strip_quotes(node_text(path, self._source))
                if not module:
                    continue
                alias_node = node.child_by_field_name("name")
                imports.append(
                    ImportData(
                        module=module,
                        line=node.start_point[0] + 1,
                        alias=node_text(alias_node, self._source) or None,
                        source_text=self.source_line(node.start_point[0] + 1),
                    )
                )
        return imports

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        function = node.child_by_field_name("function")
        if function is None:
            return None
        if function.type == "identifier":
            return node_text(function, self._source), None, "call"
        if function.type == "selector_expression":
            field = function.child_by_field_name("field")
            operand = function.child_by_field_name("operand")
            return (
                node_text(field, self._source),
                collapse(node_text(operand, self._source), 160) or None,
                "call",
            )
        text = node_text(function, self._source)
        return (text.rsplit(".", 1)[-1], None, "call") if text else None

    def variable_node_types(self) -> set[str]:
        return {"var_declaration", "const_declaration", "field_declaration"}

    def extract_variables(self, node: Node):
        results = []
        spec_types = ("var_spec", "const_spec")
        for child in node.named_children:
            if child.type in spec_types:
                type_node = child.child_by_field_name("type")
                value_node = child.child_by_field_name("value")
                for name in child.children_by_field_name("name"):
                    if name.type in ("identifier", "field_identifier"):
                        results.append(
                            (
                                node_text(name, self._source),
                                node_text(type_node, self._source) if type_node else None,
                                node.start_point[0] + 1,
                                node.end_point[0] + 1,
                                node.start_point[1],
                                node.end_point[1],
                                node_text(value_node, self._source) if value_node else None,
                            )
                        )
            elif child.type == "field_declaration":
                type_node = child.child_by_field_name("type")
                for name in child.children_by_field_name("name"):
                    results.append(
                        (
                            node_text(name, self._source),
                            node_text(type_node, self._source) if type_node else None,
                            node.start_point[0] + 1,
                            node.end_point[0] + 1,
                            node.start_point[1],
                            node.end_point[1],
                            None,
                        )
                    )
        return results

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        found = node.child_by_field_name("result")
        return collapse(node_text(found, self._source), 160) if found else None

    def is_interface_context(self, parent) -> bool:
        return parent is not None and parent.symbol_type == "interface"
