from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from tree_sitter import Language, Node, Parser, Tree

CLASS_LIKE = {"class", "interface", "struct", "trait", "enum", "impl", "namespace", "module"}
CALLABLE_TYPES = {"function", "method", "constructor", "lambda"}
IDENTIFIER_TYPES = {
    "identifier",
    "type_identifier",
    "field_identifier",
    "property_identifier",
    "variable_name",
    "name",
    "namespace_identifier",
    "constant",
    "self",
    "this",
}


@dataclass
class SymbolData:
    key: int
    name: str
    qualified_name: str
    symbol_type: str
    start_line: int
    end_line: int
    start_col: int
    end_col: int
    parent_key: int | None = None
    signature: str | None = None
    docstring: str | None = None
    decorators: list[str] = field(default_factory=list)
    parameters: list[dict[str, Any]] = field(default_factory=list)
    return_type: str | None = None
    modifiers: list[str] = field(default_factory=list)
    bases: list[str] = field(default_factory=list)
    confidence: str = "confirmed"
    metadata: dict[str, Any] = field(default_factory=dict)
    body_start_line: int | None = None


@dataclass
class ImportData:
    module: str
    names: list[str] = field(default_factory=list)
    line: int = 1
    is_relative: bool = False
    alias: str | None = None
    source_text: str | None = None


@dataclass
class CallData:
    caller_key: int | None
    name: str
    receiver: str | None = None
    line: int = 1
    column: int = 0
    confidence: str = "inferred"
    kind: str = "call"


@dataclass
class ParsedFile:
    path: str
    language: str
    symbols: list[SymbolData] = field(default_factory=list)
    imports: list[ImportData] = field(default_factory=list)
    calls: list[CallData] = field(default_factory=list)
    package: str | None = None
    module_docstring: str | None = None
    parse_ok: bool = True
    error: str | None = None
    line_count: int = 0
    had_syntax_error: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NodeRule:
    symbol_type: str
    name_field: str = "name"
    body_field: str = "body"
    confidence: str = "confirmed"


class ParserUnavailableError(RuntimeError):
    pass


def node_text(node: Node | None, source: bytes) -> str:
    if node is None:
        return ""
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def first_identifier(node: Node) -> Node | None:
    if node.type in IDENTIFIER_TYPES:
        return node
    for child in node.named_children:
        found = first_identifier(child)
        if found is not None:
            return found
    return None


def strip_quotes(value: str) -> str:
    value = value.strip()
    for prefix in ("r", "b", "f", "u", "rb", "br", "fr", "rf"):
        if value.lower().startswith(prefix + '"') or value.lower().startswith(prefix + "'"):
            value = value[len(prefix) :]
            break
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'`":
        return value[1:-1]
    return value


def collapse(value: str, limit: int = 400) -> str:
    text = " ".join(value.split())
    return text[:limit]


class BaseTreeSitterParser(ABC):
    """Shared Tree-sitter extraction pipeline.

    Language modules configure node rules, imports, calls and variable fields.
    Parsing never executes repository code.
    """

    language: str = ""
    extensions: tuple[str, ...] = ()
    node_rules: dict[str, NodeRule] = {}
    call_types: tuple[str, ...] = ()
    comment_types: tuple[str, ...] = {"comment", "line_comment", "block_comment"}

    def __init__(self) -> None:
        self._source = b""
        self._source_text = ""
        self._lines: list[str] = []
        self._symbols: list[SymbolData] = []
        self._imports: list[ImportData] = []
        self._calls: list[CallData] = []
        self._tree: Tree | None = None
        self._parser: Parser | None = None

    # -- Language loading -------------------------------------------------
    @abstractmethod
    def load_language(self) -> Language:
        raise NotImplementedError

    def get_parser(self) -> Parser:
        if self._parser is None:
            try:
                self._parser = Parser(self.load_language())
            except Exception as exc:  # pragma: no cover - environment specific
                raise ParserUnavailableError(
                    f"Tree-sitter grammar for {self.language} is unavailable: {exc}"
                ) from exc
        return self._parser

    # -- Main entry -------------------------------------------------------
    def parse(self, path: str, source: str) -> ParsedFile:
        self._source_text = source
        self._source = source.encode("utf-8", errors="replace")
        self._lines = source.splitlines()
        self._symbols = []
        self._imports = []
        self._calls = []
        try:
            tree = self.get_parser().parse(self._source)
        except Exception as exc:
            return ParsedFile(
                path=path,
                language=self.language,
                parse_ok=False,
                error=str(exc),
                line_count=len(self._lines),
            )
        self._tree = tree
        self._walk(tree.root_node, None, None, None)
        self._imports = self.extract_imports(tree.root_node)
        self._post_process()
        package = self.extract_package(tree.root_node)
        module_doc = self.extract_module_docstring(tree.root_node)
        return ParsedFile(
            path=path,
            language=self.language,
            symbols=self._symbols,
            imports=self._imports,
            calls=self._calls,
            package=package,
            module_docstring=module_doc,
            parse_ok=not tree.root_node.has_error,
            had_syntax_error=tree.root_node.has_error,
            line_count=len(self._lines),
            error="Syntax errors present; extraction may be partial."
            if tree.root_node.has_error
            else None,
        )

    # -- Traversal --------------------------------------------------------
    def _walk(
        self,
        node: Node,
        parent_symbol: SymbolData | None,
        parent_key: int | None,
        current_func_key: int | None,
        extra_decorators: list[str] | None = None,
    ) -> None:
        for child in node.named_children:
            if child.type in ("decorated_definition", "export_statement") and self.language in (
                "python",
                "javascript",
                "typescript",
            ):
                self._walk_wrapper(child, parent_symbol, parent_key, current_func_key)
                continue

            if child.type in ("decorator", "attribute", "attribute_list", "attribute_item"):
                # Annotations are captured as decorators on the symbol; their
                # internal calls are configuration, not application call flow.
                continue

            rule = self.node_rules.get(child.type)
            if rule is not None:
                symbol = self._build_symbol(
                    child, rule, parent_symbol, parent_key, extra_decorators
                )
                self._symbols.append(symbol)
                is_callable = symbol.symbol_type in CALLABLE_TYPES
                self._walk(
                    child,
                    symbol,
                    symbol.key,
                    symbol.key if is_callable else current_func_key,
                )
                continue

            if child.type in self.call_types:
                self._record_call(child, current_func_key)
                self._walk(child, parent_symbol, parent_key, current_func_key)
                continue

            if current_func_key is None and self._is_variable_node(child, parent_symbol):
                self._record_variables(child, parent_symbol, node)
                self._walk(child, parent_symbol, parent_key, current_func_key)
                continue

            self._walk(child, parent_symbol, parent_key, current_func_key)

    def _walk_wrapper(
        self,
        node: Node,
        parent_symbol: SymbolData | None,
        parent_key: int | None,
        current_func_key: int | None,
    ) -> None:
        decorators = [
            collapse(node_text(child, self._source), 160)
            for child in node.named_children
            if child.type in ("decorator", "comment") and node_text(child, self._source).strip().startswith("@")
        ]
        target = None
        for child in node.named_children:
            if child.type in self.node_rules:
                target = child
                break
        if target is None:
            self._walk(node, parent_symbol, parent_key, current_func_key)
            return
        rule = self.node_rules[target.type]
        symbol = self._build_symbol(target, rule, parent_symbol, parent_key, decorators)
        self._symbols.append(symbol)
        is_callable = symbol.symbol_type in CALLABLE_TYPES
        # Do not attribute decorator calls to the decorated function.
        self._walk(
            target,
            symbol,
            symbol.key,
            symbol.key if is_callable else current_func_key,
        )

    def _build_symbol(
        self,
        node: Node,
        rule: NodeRule,
        parent_symbol: SymbolData | None,
        parent_key: int | None,
        extra_decorators: list[str] | None,
    ) -> SymbolData:
        name = self.resolve_name(node, rule, parent_symbol)
        if not name:
            name = f"<anonymous@{node.start_point[0] + 1}>"
        symbol_type = rule.symbol_type
        if (
            symbol_type == "function"
            and parent_symbol is not None
            and parent_symbol.symbol_type in {"class", "interface", "struct", "trait", "impl"}
        ):
            symbol_type = "method"
        elif symbol_type == "function" and self.is_interface_context(parent_symbol):
            symbol_type = "method"
        qualified = f"{parent_symbol.qualified_name}.{name}" if parent_symbol else name
        body = node.child_by_field_name(rule.body_field)
        if body is None:
            body = self.find_body(node)
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1
        header_end = body.start_byte if body is not None else node.end_byte
        header = self._source[node.start_byte : header_end].decode("utf-8", errors="replace")
        signature = collapse(header, 400) or name
        decorators = list(extra_decorators or [])
        decorators.extend(self.extract_decorators(node))
        decorators = list(dict.fromkeys(d for d in decorators if d))
        parameters = self.extract_parameters(node)
        return_type = self.extract_return_type(node, body)
        modifiers = self.extract_modifiers(node)
        bases = self.extract_bases(node)
        docstring = self.extract_docstring(node, body, symbol_type)
        return SymbolData(
            key=len(self._symbols),
            name=name,
            qualified_name=qualified,
            symbol_type=symbol_type,
            start_line=start_line,
            end_line=end_line,
            start_col=node.start_point[1],
            end_col=node.end_point[1],
            parent_key=parent_key,
            signature=signature,
            docstring=docstring,
            decorators=decorators,
            parameters=parameters,
            return_type=return_type,
            modifiers=modifiers,
            bases=bases,
            confidence=rule.confidence,
            body_start_line=body.start_point[0] + 1 if body is not None else None,
        )

    def _post_process(self) -> None:
        """Hook for language-specific cleanup (dedupe, inferred symbols)."""

    # -- Naming -----------------------------------------------------------
    def resolve_name(
        self, node: Node, rule: NodeRule, parent_symbol: SymbolData | None
    ) -> str:
        name_node = node.child_by_field_name(rule.name_field)
        if name_node is None:
            name_node = first_identifier(node)
        return collapse(node_text(name_node, self._source), 200)

    def find_body(self, node: Node) -> Node | None:
        for field_name in ("body", "block", "declaration_list", "field_declaration_list"):
            found = node.child_by_field_name(field_name)
            if found is not None:
                return found
        for child in node.named_children:
            if child.type in (
                "block",
                "statement_block",
                "compound_statement",
                "declaration_list",
                "class_body",
                "interface_body",
                "field_declaration_list",
                "enum_body",
            ):
                return child
        return None

    def is_interface_context(self, parent: SymbolData | None) -> bool:
        return False

    # -- Details ----------------------------------------------------------
    def extract_parameters(self, node: Node) -> list[dict[str, Any]]:
        params_node = node.child_by_field_name("parameters")
        if params_node is None:
            params_node = node.child_by_field_name("parameter")
        if params_node is None:
            for child in node.named_children:
                if child.type in ("parameters", "formal_parameters", "parameter_list"):
                    params_node = child
                    break
        if params_node is None:
            return []
        params: list[dict[str, Any]] = []
        for child in params_node.named_children:
            if child.type in self.comment_types:
                continue
            name_node = (
                child.child_by_field_name("name")
                or child.child_by_field_name("pattern")
                or first_identifier(child)
            )
            name = collapse(node_text(name_node, self._source), 120)
            if not name:
                continue
            type_node = child.child_by_field_name("type")
            default_node = (
                child.child_by_field_name("value") or child.child_by_field_name("default")
            )
            text = node_text(child, self._source)
            params.append(
                {
                    "name": name.lstrip("*&").strip(),
                    "type": collapse(node_text(type_node, self._source), 160).lstrip(":").strip()
                    or None,
                    "default": collapse(node_text(default_node, self._source), 120) or None,
                    "optional": child.type in ("optional_parameter", "default_parameter")
                    or "?" in text.split(":")[0],
                    "variadic": text.lstrip().startswith(("*", "...", "&")),
                }
            )
            if len(params) >= 40:
                break
        return params

    def extract_return_type(self, node: Node, body: Node | None) -> str | None:
        for field in ("return_type", "result", "returns", "type"):
            found = node.child_by_field_name(field)
            if found is not None:
                text = collapse(node_text(found, self._source), 200)
                text = text.lstrip(":").lstrip("->").strip()
                return text or None
        return None

    def extract_decorators(self, node: Node) -> list[str]:
        found: list[str] = []
        for child in node.named_children:
            if child.type in (
                "decorator",
                "attribute_list",
                "attribute_item",
                "attribute",
            ):
                found.append(collapse(node_text(child, self._source), 160))
            elif child.type in ("modifiers", "modifier"):
                for line in node_text(child, self._source).splitlines():
                    line = line.strip()
                    if line.startswith("@"):
                        found.append(collapse(line, 160))
        return found

    def extract_modifiers(self, node: Node) -> list[str]:
        modifiers: list[str] = []
        for child in node.named_children:
            if child.type in ("modifiers", "modifier", "visibility_modifier", "storage_class_specifier"):
                for token in node_text(child, self._source).split():
                    if not token.startswith("@"):
                        modifiers.append(token)
        return list(dict.fromkeys(modifiers))[:12]

    def extract_bases(self, node: Node) -> list[str]:
        bases: list[str] = []
        for field in ("superclasses", "superclass", "interfaces", "base_list", "base_clause"):
            found = node.child_by_field_name(field)
            if found is not None:
                bases.extend(self._split_bases(node_text(found, self._source)))
        for child in node.named_children:
            if child.type in (
                "class_heritage",
                "base_class_clause",
                "super_interfaces",
                "extends_clause",
                "implements_clause",
                "class_interface_clause",
            ):
                bases.extend(self._split_bases(node_text(child, self._source)))
        return list(dict.fromkeys(b for b in bases if b and b.lower() not in {"extends", "implements", "public", "private", "protected", "virtual"}))[:12]

    @staticmethod
    def _split_bases(text: str) -> list[str]:
        cleaned = text.strip().strip("(){}")
        import re

        cleaned = re.sub(
            r"\b(extends|implements|public|private|protected|virtual)\b", ",", cleaned
        )
        parts = []
        for chunk in cleaned.replace("(", ",").replace(")", ",").split(","):
            chunk = chunk.strip().strip(":")
            if chunk and chunk not in {"class", "struct", "interface"}:
                parts.append(collapse(chunk, 120))
        return parts

    def extract_docstring(
        self, node: Node, body: Node | None, symbol_type: str
    ) -> str | None:
        if self.language == "python" and body is not None:
            for child in body.named_children:
                if child.type == "expression_statement" and child.named_children:
                    first = child.named_children[0]
                    if first.type == "string":
                        return strip_quotes(node_text(first, self._source))[:2000]
                break
        previous = node.prev_named_sibling
        comments: list[str] = []
        while previous is not None and previous.type in self.comment_types:
            text = node_text(previous, self._source)
            if text.lstrip().startswith(("#!/", "# -*-")) or "coding:" in text[:40]:
                previous = previous.prev_named_sibling
                continue
            comments.insert(0, text)
            previous = previous.prev_named_sibling
            if len(comments) >= 6:
                break
        if not comments:
            return None
        cleaned = []
        for comment in comments:
            for line in comment.splitlines():
                line = line.strip().lstrip("/*#!").lstrip("*").strip()
                if line and line not in ("*/",):
                    cleaned.append(line)
        return collapse(" ".join(cleaned), 1200) or None

    def extract_module_docstring(self, root: Node) -> str | None:
        if self.language == "python":
            for child in root.named_children:
                if child.type == "expression_statement" and child.named_children:
                    first = child.named_children[0]
                    if first.type == "string":
                        return strip_quotes(node_text(first, self._source))[:3000]
                break
        return None

    def extract_package(self, root: Node) -> str | None:
        for child in root.named_children:
            if child.type in ("package_declaration", "package_clause"):
                text = node_text(child, self._source).replace("package", "").replace(";", "").strip()
                if text:
                    return text
            if child.type in ("namespace_definition", "namespace_declaration"):
                name = child.child_by_field_name("name")
                if name is not None:
                    return node_text(name, self._source)
        return None

    # -- Imports ----------------------------------------------------------
    def extract_imports(self, root: Node) -> list[ImportData]:
        return []

    # -- Calls ------------------------------------------------------------
    def _record_call(self, node: Node, current_func_key: int | None) -> None:
        info = self.extract_call(node)
        if info is None:
            return
        name, receiver, kind = info
        if not name or len(name) > 300:
            return
        self._calls.append(
            CallData(
                caller_key=current_func_key,
                name=name,
                receiver=receiver,
                line=node.start_point[0] + 1,
                column=node.start_point[1],
                kind=kind,
            )
        )

    def extract_call(self, node: Node) -> tuple[str, str | None, str] | None:
        return None

    # -- Variables --------------------------------------------------------
    def _is_variable_node(self, node: Node, parent_symbol: SymbolData | None) -> bool:
        return node.type in self.variable_node_types()

    def variable_node_types(self) -> set[str]:
        return set()

    def _record_variables(
        self, node: Node, parent_symbol: SymbolData | None, parent_node: Node
    ) -> None:
        if self.is_module_or_class_scope(parent_node, parent_symbol):
            for item in self.extract_variables(node):
                name, type_text, start_line, end_line, start_col, end_col, value = item
                if not name or len(name) > 200:
                    continue
                qualified = (
                    f"{parent_symbol.qualified_name}.{name}" if parent_symbol else name
                )
                self._symbols.append(
                    SymbolData(
                        key=len(self._symbols),
                        name=name,
                        qualified_name=qualified,
                        symbol_type="constant" if name.isupper() else "variable",
                        start_line=start_line,
                        end_line=end_line,
                        start_col=start_col,
                        end_col=end_col,
                        parent_key=parent_symbol.key if parent_symbol else None,
                        signature=collapse(
                            node_text(node, self._source).splitlines()[0] if self._lines else name,
                            220,
                        ),
                        return_type=collapse(type_text or "", 160) or None,
                        metadata={"value": collapse(value or "", 200)},
                    )
                )

    def is_module_or_class_scope(
        self, parent_node: Node, parent_symbol: SymbolData | None
    ) -> bool:
        if parent_symbol is None:
            return parent_node.type in (
                "module",
                "program",
                "translation_unit",
                "source_file",
                "compilation_unit",
            )
        return parent_symbol.symbol_type in CLASS_LIKE

    def extract_variables(
        self, node: Node
    ) -> list[tuple[str, str | None, int, int, int, int, str | None]]:
        return []

    # -- Helpers ----------------------------------------------------------
    def source_line(self, line: int) -> str:
        if 1 <= line <= len(self._lines):
            return self._lines[line - 1]
        return ""

    def walk_nodes(self, node: Node):
        yield node
        for child in node.named_children:
            yield from self.walk_nodes(child)


def make_parser(parser_cls: type[BaseTreeSitterParser]) -> BaseTreeSitterParser:
    return parser_cls()
