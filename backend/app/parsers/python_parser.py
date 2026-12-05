from __future__ import annotations

from tree_sitter import Language, Node

from app.parsers.base import (
    BaseTreeSitterParser,
    ImportData,
    NodeRule,
    collapse,
    first_identifier,
    node_text,
    strip_quotes,
)


class PythonParser(BaseTreeSitterParser):
    language = "python"
    extensions = (".py", ".pyi")
    node_rules = {
        "function_definition": NodeRule("function", "name", "body"),
        "class_definition": NodeRule("class", "name", "body"),
    }
    call_types = ("call",)

    def load_language(self) -> Language:
        import tree_sitter_python

        return Language(tree_sitter_python.language())

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "import_statement":
                for child in node.named_children:
                    if child.type == "dotted_name" and child.parent is not None and child.parent.type == "aliased_import":
                        continue
                    if child.type == "aliased_import":
                        module = child.child_by_field_name("name")
                        alias = child.child_by_field_name("alias")
                        imports.append(
                            ImportData(
                                module=node_text(module, self._source),
                                line=node.start_point[0] + 1,
                                alias=node_text(alias, self._source) or None,
                                source_text=self.source_line(node.start_point[0] + 1),
                            )
                        )
                    elif child.type == "dotted_name":
                        imports.append(
                            ImportData(
                                module=node_text(child, self._source),
                                line=node.start_point[0] + 1,
                                source_text=self.source_line(node.start_point[0] + 1),
                            )
                        )
            elif node.type == "import_from_statement":
                module_node = node.child_by_field_name("module_name")
                module_text = node_text(module_node, self._source)
                is_relative = module_text.startswith(".")
                names = [
                    node_text(child, self._source)
                    for child in node.children_by_field_name("name")
                    if child.type in ("dotted_name", "identifier")
                ]
                if not names:
                    for child in node.named_children:
                        if child.type == "wildcard_import":
                            names.append("*")
                        elif child.type == "dotted_name" and child != module_node:
                            names.append(node_text(child, self._source))
                imports.append(
                    ImportData(
                        module=module_text,
                        names=[n.split(".")[-1] for n in names],
                        line=node.start_point[0] + 1,
                        is_relative=is_relative,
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
        if function.type == "attribute":
            attr = function.child_by_field_name("attribute")
            obj = function.child_by_field_name("object")
            return (
                node_text(attr, self._source),
                collapse(node_text(obj, self._source), 160) or None,
                "call",
            )
        text = node_text(function, self._source)
        return (text.rsplit(".", 1)[-1].strip("()"), None, "call") if text else None

    def variable_node_types(self) -> set[str]:
        return {"assignment"}

    def extract_variables(self, node: Node):
        left = node.child_by_field_name("left")
        right = node.child_by_field_name("right")
        if left is None:
            return []
        right_type = right.type if right is not None else ""
        if right_type in ("lambda", "dictionary_splat", "list_splat"):
            return []
        names: list[Node] = []
        if left.type == "identifier":
            names = [left]
        elif left.type in ("pattern_list", "tuple_pattern", "list_pattern"):
            names = [c for c in left.named_children if c.type == "identifier"]
        results = []
        for name_node in names:
            results.append(
                (
                    node_text(name_node, self._source),
                    right.type if right is not None else None,
                    node.start_point[0] + 1,
                    node.end_point[0] + 1,
                    node.start_point[1],
                    node.end_point[1],
                    node_text(right, self._source) if right is not None else None,
                )
            )
        return results

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        found = node.child_by_field_name("return_type")
        return collapse(node_text(found, self._source), 200) if found else None

    def is_interface_context(self, parent) -> bool:
        return False

    def extract_docstring(self, node: Node, body: Node | None, symbol_type: str):
        # Python's body docstring is handled by the base implementation.
        return super().extract_docstring(node, body, symbol_type)

    def resolve_name(self, node: Node, rule: NodeRule, parent) -> str:
        name = node.child_by_field_name("name")
        if name is None and node.type == "assignment":
            name = first_identifier(node.child_by_field_name("left"))
        return collapse(node_text(name, self._source), 200)

    def extract_module_docstring(self, root: Node) -> str | None:
        for child in root.named_children:
            if child.type == "expression_statement" and child.named_children:
                first = child.named_children[0]
                if first.type == "string":
                    return strip_quotes(node_text(first, self._source))[:3000]
            break
        return None
