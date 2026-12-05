from __future__ import annotations

from app.parsers.base import BaseTreeSitterParser, ParserUnavailableError
from app.parsers.c_parser import CParser
from app.parsers.cpp_parser import CppParser
from app.parsers.csharp_parser import CSharpParser
from app.parsers.go_parser import GoParser
from app.parsers.java_parser import JavaParser
from app.parsers.javascript_parser import JavaScriptParser
from app.parsers.php_parser import PhpParser
from app.parsers.python_parser import PythonParser
from app.parsers.rust_parser import RustParser
from app.parsers.typescript_parser import TsxParser, TypeScriptParser

PARSER_CLASSES = [
    PythonParser,
    JavaScriptParser,
    TypeScriptParser,
    TsxParser,
    JavaParser,
    CParser,
    CppParser,
    GoParser,
    PhpParser,
    RustParser,
    CSharpParser,
]

SUPPORTED_LANGUAGES = {
    "python": {"display": "Python", "extensions": [".py", ".pyi"]},
    "javascript": {"display": "JavaScript", "extensions": [".js", ".jsx", ".mjs", ".cjs"]},
    "typescript": {"display": "TypeScript", "extensions": [".ts", ".tsx", ".mts", ".cts"]},
    "java": {"display": "Java", "extensions": [".java"]},
    "c": {"display": "C", "extensions": [".c", ".h"]},
    "cpp": {"display": "C++", "extensions": [".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx"]},
    "go": {"display": "Go", "extensions": [".go"]},
    "php": {"display": "PHP", "extensions": [".php"]},
    "rust": {"display": "Rust", "extensions": [".rs"]},
    "csharp": {"display": "C#", "extensions": [".cs"]},
}


class ParserRegistry:
    """Lazily instantiates one parser per supported language/grammar."""

    def __init__(self) -> None:
        self._instances: dict[str, BaseTreeSitterParser] = {}
        self._by_extension: dict[str, type[BaseTreeSitterParser]] = {}
        for parser_cls in PARSER_CLASSES:
            for extension in parser_cls.extensions:
                self._by_extension[extension] = parser_cls

    def parser_for_language(self, language: str) -> BaseTreeSitterParser | None:
        if language in self._instances:
            return self._instances[language]
        for parser_cls in PARSER_CLASSES:
            if parser_cls.language == language and language != "typescript":
                if parser_cls is TypeScriptParser or parser_cls is TsxParser:
                    continue
                instance = parser_cls()
                self._instances[language] = instance
                return instance
        # TypeScript uses .ts by default; .tsx is handled by extension.
        if language == "typescript":
            instance = TypeScriptParser()
            self._instances[language] = instance
            return instance
        return None

    def parser_for_path(self, path: str) -> BaseTreeSitterParser | None:
        lowered = path.lower()
        for extension, parser_cls in sorted(
            self._by_extension.items(), key=lambda item: len(item[0]), reverse=True
        ):
            if lowered.endswith(extension):
                key = parser_cls.__name__
                if key in self._instances:
                    return self._instances[key]
                instance = parser_cls()
                self._instances[key] = instance
                return instance
        return None

    def supported_extensions(self) -> list[str]:
        return sorted(self._by_extension.keys())

    def validate_grammars(self) -> list[str]:
        problems = []
        for parser_cls in PARSER_CLASSES:
            try:
                parser_cls().get_parser()
            except ParserUnavailableError as exc:
                problems.append(str(exc))
        return problems


registry = ParserRegistry()
