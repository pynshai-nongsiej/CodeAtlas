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


class JavaScriptParser(BaseTreeSitterParser):
    language = "javascript"
    extensions = (".js", ".jsx", ".mjs", ".cjs")
    node_rules = {
        "function_declaration": NodeRule("function", "name", "body"),
        "generator_function_declaration": NodeRule("function", "name", "body"),
        "function_expression": NodeRule("function", "name", "body"),
        "generator_function": NodeRule("function", "name", "body"),
        "arrow_function": NodeRule("function", "name", "body"),
        "class_declaration": NodeRule("class", "name", "body"),
        "class": NodeRule("class", "name", "body"),
        "method_definition": NodeRule("method", "name", "body"),
    }
    call_types = ("call_expression", "new_expression")

    def load_language(self) -> Language:
        import tree_sitter_javascript

        return Language(tree_sitter_javascript.language())

    def resolve_name(self, node: Node, rule: NodeRule, parent) -> str:
        name = node.child_by_field_name("name")
        if name is not None:
            return collapse(node_text(name, self._source), 200)
        ancestor = node.parent
        depth = 0
        while ancestor is not None and depth < 4:
            if ancestor.type in (
                "variable_declarator",
                "public_field_definition",
                "pair",
                "assignment_expression",
                "property_definition",
            ):
                name = ancestor.child_by_field_name("name") or ancestor.child_by_field_name("key")
                if name is not None:
                    return collapse(node_text(name, self._source), 200)
            if ancestor.type in ("export_statement", "statement_block", "program"):
                break
            ancestor = ancestor.parent
            depth += 1
        return ""

    def extract_imports(self, root: Node) -> list[ImportData]:
        imports: list[ImportData] = []
        for node in self.walk_nodes(root):
            if node.type == "import_statement":
                source_node = node.child_by_field_name("source")
                module = strip_quotes(node_text(source_node, self._source))
                if not module:
                    continue
                names: list[str] = []
                for child in node.named_children:
                    if child.type == "import_clause":
                        for part in child.named_children:
                            if part.type == "identifier":
                                names.append(node_text(part, self._source))
                            elif part.type in ("named_imports", "namespace_import"):
                                for spec in part.named_children:
                                    if spec.type == "import_specifier":
                                        imported = spec.child_by_field_name("name")
                                        names.append(node_text(imported, self._source))
                                    else:
                                        names.append(node_text(spec, self._source))
                imports.append(
                    ImportData(
                        module=module,
                        names=[n for n in names if n and n != "*"],
                        line=node.start_point[0] + 1,
                        is_relative=module.startswith("."),
                        source_text=self.source_line(node.start_point[0] + 1),
                    )
                )
            elif node.type == "export_statement":
                source_node = node.child_by_field_name("source")
                if source_node is not None:
                    module = strip_quotes(node_text(source_node, self._source))
                    if module:
                        imports.append(
                            ImportData(
                                module=module,
                                line=node.start_point[0] + 1,
                                is_relative=module.startswith("."),
                                source_text=self.source_line(node.start_point[0] + 1),
                            )
                        )
            elif node.type == "call_expression":
                function = node.child_by_field_name("function")
                if function is not None and node_text(function, self._source) in ("require", "import"):
                    arguments = node.child_by_field_name("arguments")
                    if arguments is not None and arguments.named_children:
                        module = strip_quotes(
                            node_text(arguments.named_children[0], self._source)
                        )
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
        if node.type == "new_expression":
            constructor = node.child_by_field_name("constructor")
            if constructor is None:
                constructor = node.named_children[0] if node.named_children else None
            text = node_text(constructor, self._source)
            return (text.rsplit(".", 1)[-1], None, "construct") if text else None
        function = node.child_by_field_name("function")
        if function is None:
            return None
        if function.type == "identifier":
            return node_text(function, self._source), None, "call"
        if function.type == "member_expression":
            prop = function.child_by_field_name("property")
            obj = function.child_by_field_name("object")
            name = node_text(prop, self._source)
            if name in ("call", "apply", "bind") and obj is not None and obj.type == "member_expression":
                prop = obj.child_by_field_name("property")
                name = node_text(prop, self._source)
            return (
                name,
                collapse(node_text(obj, self._source), 160) or None,
                "call",
            )
        if function.type in ("parenthesized_expression", "subscript_expression"):
            text = node_text(function, self._source)
            return (text.rsplit(".", 1)[-1].strip("()"), None, "call") if text else None
        text = node_text(function, self._source)
        return (text.rsplit(".", 1)[-1] or None, None, "call")

    def variable_node_types(self) -> set[str]:
        return {"lexical_declaration", "variable_declaration", "public_field_definition"}

    def extract_variables(self, node: Node):
        results = []
        if node.type == "public_field_definition":
            name = node.child_by_field_name("name")
            value = node.child_by_field_name("value")
            if name is not None:
                results.append(
                    (
                        node_text(name, self._source),
                        None,
                        node.start_point[0] + 1,
                        node.end_point[0] + 1,
                        node.start_point[1],
                        node.end_point[1],
                        node_text(value, self._source) if value is not None else None,
                    )
                )
            return results
        declaration_text = node_text(node, self._source)
        decl_kind = declaration_text.split(" ", 1)[0]
        for declarator in node.named_children:
            if declarator.type != "variable_declarator":
                continue
            name = declarator.child_by_field_name("name")
            value = declarator.child_by_field_name("value")
            if name is None or name.type not in ("identifier", "property_identifier"):
                continue
            if value is not None and value.type in (
                "arrow_function",
                "function_expression",
                "function",
                "class",
                "generator_function",
            ):
                continue
            results.append(
                (
                    node_text(name, self._source),
                    None,
                    node.start_point[0] + 1,
                    node.end_point[0] + 1,
                    node.start_point[1],
                    node.end_point[1],
                    node_text(value, self._source) if value is not None else None,
                )
            )
        return results
