from __future__ import annotations

import logging
import time
from collections import Counter, defaultdict
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.base import new_id, utcnow
from app.database.session import SessionLocal
from app.models import (
    AnalysisFinding,
    AnalysisRun,
    ApiEndpoint,
    ArchitectureComponent,
    DatabaseModel,
    DatabaseRelationship,
    Dependency,
    Embedding,
    FunctionCall,
    ImportRecord,
    RepoFile,
    Repository,
    Symbol,
)
from app.parsers.base import ParsedFile, SymbolData
from app.parsers.registry import registry
from app.services.api_detection_service import SourceUnit, detect_endpoints
from app.services.architecture_service import build_architecture
from app.services.call_resolution import resolve_calls
from app.services.database_detection_service import detect_database_models
from app.services.framework_service import detect_frameworks
from app.services.import_resolution import FileRow, ImportRow, ImportResolver
from app.services.insight_service import generate_findings
from app.services.repository_service import DiscoveryResult, discover_files
from app.services.settings_service import get_analysis_settings

logger = logging.getLogger(__name__)

STAGES = [
    ("validating", "Validate repository"),
    ("discovering", "Discover files"),
    ("languages", "Detect languages"),
    ("frameworks", "Detect frameworks"),
    ("indexing", "Index files"),
    ("parsing", "Parse syntax and extract symbols"),
    ("imports", "Resolve imports"),
    ("dependencies", "Build dependency graph"),
    ("calls", "Resolve function calls"),
    ("endpoints", "Detect API endpoints"),
    ("database", "Detect database models"),
    ("architecture", "Classify architecture"),
    ("insights", "Analyze code quality"),
    ("embeddings", "Build semantic index"),
    ("saving", "Save analysis results"),
]

STAGE_PROGRESS = {
    "validating": 3,
    "discovering": 8,
    "languages": 12,
    "frameworks": 15,
    "indexing": 20,
    "parsing": 55,
    "imports": 60,
    "dependencies": 66,
    "calls": 73,
    "endpoints": 79,
    "database": 84,
    "architecture": 89,
    "insights": 93,
    "embeddings": 96,
    "saving": 98,
}


class AnalysisError(RuntimeError):
    pass


def _update_stage(
    db: Session,
    run: AnalysisRun,
    stage: str,
    detail: str | None = None,
    progress: int | None = None,
) -> None:
    value = progress if progress is not None else STAGE_PROGRESS.get(stage, run.progress)
    run.stage = stage
    run.progress = value
    stage_progress = dict(run.stage_progress or {})
    stage_progress[stage] = {
        "status": "completed",
        "progress": 100,
        "detail": detail,
    }
    run.stage_progress = stage_progress
    db.commit()


def _start_stage(db: Session, run: AnalysisRun, stage: str, progress: int | None = None) -> None:
    run.stage = stage
    run.progress = progress if progress is not None else STAGE_PROGRESS.get(stage, run.progress)
    stage_progress = dict(run.stage_progress or {})
    stage_progress[stage] = {"status": "running", "progress": 0, "detail": None}
    run.stage_progress = stage_progress
    db.commit()


def execute_analysis(repository_id: str, analysis_id: str, options: dict | None = None) -> None:
    db = SessionLocal()
    started = time.monotonic()
    try:
        repository = db.get(Repository, repository_id)
        run = db.get(AnalysisRun, analysis_id)
        if repository is None or run is None:
            logger.error(
                "Analysis run missing repository=%s analysis=%s", repository_id, analysis_id
            )
            return
        run.status = "running"
        run.started_at = utcnow()
        container = Path(repository.storage_path)
        target = container if container.exists() else container
        if not target.is_dir():
            raise AnalysisError(
                "Repository storage is missing. Re-import the repository and run analysis again."
            )
        repository.status = "analyzing"
        db.commit()

        options = options or {}
        analysis_settings = get_analysis_settings(db)
        custom_patterns = list(repository.excluded_patterns or []) + list(
            analysis_settings.get("excluded_patterns") or []
        )
        max_file_bytes = int(options.get("max_file_bytes") or analysis_settings.get("max_file_bytes") or settings.max_file_bytes)
        generate_embeddings = bool(options.get("generate_embeddings"))

        _start_stage(db, run, "validating", 1)
        if not any(target.iterdir()):
            raise AnalysisError("The repository directory is empty.")
        _update_stage(db, run, "validating", "Repository root and storage are accessible.")

        _start_stage(db, run, "discovering", 4)
        discovery: DiscoveryResult = discover_files(target, custom_patterns)
        if not discovery.files:
            raise AnalysisError(
                "No indexable files were found. The repository may only contain excluded or secret files."
            )
        warnings: list[str] = list(discovery.warnings)
        _update_stage(
            db,
            run,
            "discovering",
            f"Discovered {len(discovery.files)} files in {discovery.directory_count} directories.",
        )

        _start_stage(db, run, "languages")
        language_counts: Counter = Counter()
        language_lines: Counter = Counter()
        for discovered in discovery.files:
            if discovered.language:
                language_counts[discovered.language] += 1
                language_lines[discovered.language] += discovered.line_count
        unsupported = sum(
            1 for file in discovery.files if not file.is_binary and not file.language
        )
        primary_language = (
            language_counts.most_common(1)[0][0] if language_counts else None
        )
        _update_stage(
            db,
            run,
            "languages",
            f"{len(language_counts)} source languages detected"
            + (f"; primary language is {primary_language}." if primary_language else "."),
        )

        _start_stage(db, run, "frameworks")
        frameworks, framework_details = detect_frameworks(discovery.files, target)
        _update_stage(
            db,
            run,
            "frameworks",
            f"Detected {len(frameworks)} frameworks: {', '.join(frameworks)}"
            if frameworks
            else "No major frameworks detected from manifests or project structure.",
        )

        # Replace prior analysis data, keeping conversations.
        _start_stage(db, run, "indexing", 18)
        _clear_repository_analysis(db, repository_id)

        file_models: list[RepoFile] = []
        content_by_file_id: dict[str, str] = {}
        content_by_path: dict[str, str] = {}
        discovered_by_path = {file.path: file for file in discovery.files}
        for discovered in discovery.files:
            file_model = RepoFile(
                id=new_id(),
                repository_id=repository_id,
                path=discovered.path,
                name=discovered.name,
                directory=discovered.directory,
                extension=discovered.extension,
                language=discovered.language,
                size_bytes=discovered.size_bytes,
                line_count=discovered.line_count,
                content_hash=discovered.content_hash,
                is_binary=discovered.is_binary,
                is_secret=False,
                parse_status="pending",
                metadata_json={"truncated": discovered.truncated},
            )
            file_models.append(file_model)
            if discovered.content is not None:
                content_by_file_id[file_model.id] = discovered.content
                content_by_path[discovered.path] = discovered.content
        db.add_all(file_models)
        db.commit()
        file_by_path = {file.path: file for file in file_models}
        _update_stage(
            db, run, "indexing", f"Indexed {len(file_models)} files and {discovery.directory_count} directories."
        )

        # Parse source files
        _start_stage(db, run, "parsing", 22)
        parsed_by_file_id: dict[str, ParsedFile] = {}
        parsed_symbols_by_file_id: dict[str, list[SymbolData]] = {}
        symbol_temp_map: dict[tuple[str, int], Symbol] = {}
        parsed_count = 0
        parse_error_count = 0
        skipped_count = 0
        parseable_files = [
            file
            for file in discovery.files
            if file.language
            and not file.is_binary
            and file.content is not None
            and not file.truncated
            and file.size_bytes <= max_file_bytes
        ]
        total_parseable = len(parseable_files)
        for index, discovered in enumerate(parseable_files, start=1):
            file_model = file_by_path[discovered.path]
            parser = registry.parser_for_path(discovered.path)
            if parser is None:
                file_model.parse_status = "unsupported"
                file_model.parse_error = "No parser is available for this file type."
                skipped_count += 1
                continue
            try:
                parsed = parser.parse(discovered.path, discovered.content or "")
            except Exception as exc:
                file_model.parse_status = "failed"
                file_model.parse_error = str(exc)[:500]
                parse_error_count += 1
                warnings.append(f"Parsing failed for {discovered.path}: {str(exc)[:200]}")
                continue
            parsed_by_file_id[file_model.id] = parsed
            parsed_symbols_by_file_id[file_model.id] = parsed.symbols
            file_model.metadata_json = {
                **(file_model.metadata_json or {}),
                "package": parsed.package,
                "moduleDocstring": parsed.module_docstring,
            }
            _persist_parsed_file(
                db,
                repository_id,
                file_model,
                parsed,
                symbol_temp_map,
                parsed_symbols_by_file_id,
                content_by_file_id,
            )
            if parsed.had_syntax_error or not parsed.parse_ok:
                file_model.parse_status = "partial"
                parse_error_count += 1
                warnings.append(
                    f"{discovered.path} contains syntax errors; extraction is partial."
                )
            else:
                file_model.parse_status = "parsed"
                parsed_count += 1
            # Persist call symbols link after symbols were committed.
            if index % 10 == 0 or index == total_parseable:
                progress = 22 + int((index / max(total_parseable, 1)) * 33)
                run.stage = "parsing"
                run.progress = min(progress, 55)
                stage_progress = dict(run.stage_progress or {})
                stage_progress["parsing"] = {
                    "status": "running",
                    "progress": int((index / max(total_parseable, 1)) * 100),
                    "detail": f"{index}/{total_parseable} files parsed",
                }
                run.stage_progress = stage_progress
            if index % 25 == 0:
                db.commit()
        # Update non-parseable source files
        for file in file_models:
            if file.is_binary:
                file.parse_status = "binary"
            elif not file.language:
                file.parse_status = "unsupported"
            elif (file.metadata_json or {}).get("truncated") or file.size_bytes > max_file_bytes:
                file.parse_status = "skipped"
                file.parse_error = "File exceeds the parsing size limit; metadata indexed only."
        db.commit()
        _update_stage(
            db,
            run,
            "parsing",
            f"Parsed {parsed_count} files, {parse_error_count} partial/error, {skipped_count} unsupported.",
        )

        # Resolve imports
        _start_stage(db, run, "imports")
        file_rows = [
            FileRow(
                id=file.id,
                path=file.path,
                language=file.language,
                package=(file.metadata_json or {}).get("package"),
            )
            for file in file_models
        ]
        import_rows_db = (
            db.query(ImportRecord).filter(ImportRecord.repository_id == repository_id).all()
        )
        resolver = ImportResolver(file_rows, repository.storage_path)
        resolved_count = 0
        for record in import_rows_db:
            importer = next((f for f in file_rows if f.id == record.file_id), None)
            if importer is None:
                continue
            resolution = resolver.resolve(
                importer,
                ImportRow(
                    id=record.id,
                    file_id=record.file_id,
                    module=record.module,
                    is_relative=record.is_relative,
                    names=record.imported_names or [],
                    line=record.line,
                ),
            )
            record.resolved_file_id = resolution.resolved_file_id
            record.is_external = resolution.is_external
            record.resolution = resolution.strategy
            if resolution.resolved_file_id:
                resolved_count += 1
        db.commit()
        _update_stage(
            db,
            run,
            "imports",
            f"Resolved {resolved_count} of {len(import_rows_db)} import statements to repository files.",
        )

        # Dependencies
        _start_stage(db, run, "dependencies")
        dependency_count = _persist_dependencies(
            db, repository_id, import_rows_db
        )
        _update_stage(
            db, run, "dependencies", f"Built {dependency_count} internal dependency edges."
        )

        # Calls
        _start_stage(db, run, "calls")
        symbols = db.query(Symbol).filter(Symbol.repository_id == repository_id).all()
        calls = db.query(FunctionCall).filter(FunctionCall.repository_id == repository_id).all()
        resolutions = resolve_calls(symbols, calls, import_rows_db)
        resolved_calls = 0
        for call in calls:
            resolution = resolutions.get(call.id)
            if not resolution:
                continue
            call.callee_symbol_id = resolution["callee_symbol_id"]
            call.is_resolved = resolution["resolved"]
            call.confidence = resolution["confidence"]
            call.resolution_strategy = resolution["strategy"]
            if resolution["resolved"]:
                resolved_calls += 1
        db.commit()
        _update_stage(
            db,
            run,
            "calls",
            f"Resolved {resolved_calls} of {len(calls)} calls; unresolved calls are kept as inferred.",
        )

        # Source units for framework intelligence
        units: list[SourceUnit] = []
        for file in file_models:
            parsed = parsed_by_file_id.get(file.id)
            if parsed is None or file.id not in content_by_file_id:
                continue
            units.append(
                SourceUnit(
                    file_id=file.id,
                    path=file.path,
                    language=file.language,
                    content=content_by_file_id[file.id],
                    symbols=parsed.symbols,
                    package=parsed.package,
                )
            )

        # Endpoints
        _start_stage(db, run, "endpoints")
        endpoint_data = detect_endpoints(units, frameworks)
        endpoint_count = _persist_endpoints(
            db, repository_id, endpoint_data, file_by_id={file.id: file for file in file_models}
        )
        if endpoint_data:
            inferred_endpoints = sum(1 for e in endpoint_data if e.confidence != "confirmed")
            if inferred_endpoints:
                warnings.append(
                    f"{inferred_endpoints} endpoint(s) have inferred HTTP methods or paths and are marked accordingly."
                )
        _update_stage(db, run, "endpoints", f"Detected {endpoint_count} API endpoints.")

        # Database models
        _start_stage(db, run, "database")
        models, relationships = detect_database_models(units)
        model_count = _persist_database_models(db, repository_id, models, relationships)
        _update_stage(db, run, "database", f"Detected {model_count} database models.")

        # Architecture
        _start_stage(db, run, "architecture")
        endpoint_file_ids = {endpoint.file_id for endpoint in endpoint_data}
        model_file_ids = {model.file_id for model in models}
        components, entry_points, patterns = build_architecture(
            file_models,
            content_by_file_id,
            endpoint_file_ids,
            model_file_ids,
            frameworks,
        )
        for component in components:
            db.add(
                ArchitectureComponent(
                    repository_id=repository_id,
                    name=component.name,
                    component_type=component.component_type,
                    layer=component.layer,
                    description=component.description,
                    file_ids=component.file_ids,
                    symbol_ids=[],
                    confidence=component.confidence,
                    evidence={**component.evidence, "key": component.key},
                )
            )
        db.commit()
        _update_stage(
            db,
            run,
            "architecture",
            f"Classified {len(components)} architecture components across {len(entry_points)} entry points.",
        )

        # Insights
        _start_stage(db, run, "insights")
        dependencies = (
            db.query(Dependency).filter(Dependency.repository_id == repository_id).all()
        )
        finding_data = generate_findings(
            file_models, content_by_file_id, symbols, dependencies, import_rows_db
        )
        for finding in finding_data:
            db.add(
                AnalysisFinding(
                    repository_id=repository_id,
                    analysis_id=analysis_id,
                    finding_type=finding.finding_type,
                    severity=finding.severity,
                    title=finding.title,
                    description=finding.description,
                    file_id=finding.file_id,
                    symbol_id=finding.symbol_id,
                    line=finding.line,
                    metric=finding.metric,
                    evidence=finding.evidence,
                )
            )
        db.commit()
        _update_stage(
            db, run, "insights", f"Generated {len(finding_data)} structural findings."
        )

        # Embeddings (optional)
        if generate_embeddings:
            _start_stage(db, run, "embeddings")
            from app.services.ai_service import build_embeddings

            try:
                import asyncio

                count, embedding_error = asyncio.run(build_embeddings(db, repository))
                if embedding_error:
                    warnings.append(embedding_error)
                _update_stage(
                    db, run, "embeddings", f"Built {count} semantic embedding chunks."
                )
            except Exception as exc:
                warnings.append(f"Semantic index generation failed: {str(exc)[:200]}")
                _update_stage(db, run, "embeddings", "Semantic index generation failed.")

        # Final stats and repository summary
        _start_stage(db, run, "saving")
        symbol_counts = Counter(symbol.symbol_type for symbol in symbols)
        endpoint_rows = (
            db.query(ApiEndpoint).filter(ApiEndpoint.repository_id == repository_id).count()
        )
        internal_dependencies = sum(
            1 for dependency in dependencies if dependency.target_file_id is not None
        )
        external_modules = {
            dependency.target_module
            for dependency in dependencies
            if dependency.is_external
        }
        line_count = sum(file.line_count for file in file_models if not file.is_binary)
        repository.primary_language = primary_language
        repository.languages = dict(language_counts)
        repository.frameworks = frameworks
        repository.file_count = len(file_models)
        repository.directory_count = discovery.directory_count
        repository.line_count = line_count
        repository.symbol_count = len(symbols)
        repository.endpoint_count = endpoint_rows
        repository.dependency_count = internal_dependencies
        repository.last_analysis_id = analysis_id
        repository.last_analyzed_at = utcnow()
        repository.summary = _build_summary(
            repository,
            file_models,
            languages=language_counts,
            frameworks=frameworks,
            symbols_count=len(symbols),
            function_count=symbol_counts.get("function", 0) + symbol_counts.get("method", 0),
            class_count=symbol_counts.get("class", 0) + symbol_counts.get("struct", 0),
            endpoint_count=endpoint_rows,
            model_count=model_count,
            entry_points=entry_points,
            components=components,
        )
        repository.import_metadata = {
            **(repository.import_metadata or {}),
            "frameworkDetails": framework_details,
            "entryPoints": entry_points,
            "architecturePatterns": patterns,
            "stats": {
                "parsedFiles": parsed_count,
                "partialFiles": parse_error_count,
                "unsupportedFiles": unsupported + skipped_count,
                "binaryFiles": sum(1 for file in file_models if file.is_binary),
                "internalDependencies": internal_dependencies,
                "externalModules": len(external_modules),
                "symbolsByType": dict(symbol_counts),
                "linesByLanguage": dict(language_lines),
                "resolvedCalls": resolved_calls,
                "totalCalls": len(calls),
                "resolvedImports": resolved_count,
                "totalImports": len(import_rows_db),
                "databaseModels": model_count,
            },
        }
        duration_ms = int((time.monotonic() - started) * 1000)
        run.status = "completed_with_warnings" if warnings else "completed"
        repository.status = run.status
        run.completed_at = utcnow()
        run.duration_ms = duration_ms
        run.warnings = warnings[:200]
        run.stats = {
            "files": len(file_models),
            "directories": discovery.directory_count,
            "lines": line_count,
            "symbols": len(symbols),
            "symbolsByType": dict(symbol_counts),
            "languages": dict(language_counts),
            "frameworks": frameworks,
            "endpoints": endpoint_rows,
            "databaseModels": model_count,
            "internalDependencies": internal_dependencies,
            "externalModules": len(external_modules),
            "findings": len(finding_data),
            "resolvedImports": resolved_count,
            "totalImports": len(import_rows_db),
            "resolvedCalls": resolved_calls,
            "totalCalls": len(calls),
            "durationMs": duration_ms,
        }
        run.progress = 100
        stage_progress = dict(run.stage_progress or {})
        stage_progress["saving"] = {
            "status": "completed",
            "progress": 100,
            "detail": "Analysis results saved.",
        }
        run.stage_progress = stage_progress
        run.stage = "completed"
        db.commit()
        logger.info(
            "Analysis completed repository=%s analysis=%s files=%s symbols=%s duration_ms=%s",
            repository_id,
            analysis_id,
            len(file_models),
            len(symbols),
            duration_ms,
            extra={"repository_id": repository_id, "analysis_id": analysis_id, "duration_ms": duration_ms},
        )
    except AnalysisError as exc:
        _fail_run(db, analysis_id, repository_id, str(exc), started)
    except Exception as exc:  # noqa: BLE001 - worker boundary
        logger.exception("Analysis failed for repository %s", repository_id)
        _fail_run(
            db,
            analysis_id,
            repository_id,
            f"Unexpected analysis error: {exc}",
            started,
        )
    finally:
        db.close()


def _fail_run(db: Session, analysis_id: str, repository_id: str, message: str, started: float) -> None:
    try:
        db.rollback()
        run = db.get(AnalysisRun, analysis_id)
        repository = db.get(Repository, repository_id)
        if run is not None:
            run.status = "failed"
            run.error = message[:2000]
            run.completed_at = utcnow()
            run.duration_ms = int((time.monotonic() - started) * 1000)
            run.stage_progress = {
                **(run.stage_progress or {}),
                run.stage: {"status": "failed", "progress": run.progress, "detail": message[:500]},
            }
        if repository is not None:
            repository.status = "failed"
        db.commit()
    except Exception:
        logger.exception("Could not persist analysis failure state")


def _clear_repository_analysis(db: Session, repository_id: str) -> None:
    for model in (
        AnalysisFinding,
        DatabaseRelationship,
        DatabaseModel,
        ApiEndpoint,
        ArchitectureComponent,
        FunctionCall,
        Dependency,
        ImportRecord,
        Embedding,
        Symbol,
        RepoFile,
    ):
        db.query(model).filter(model.repository_id == repository_id).delete(
            synchronize_session=False
        )
    db.commit()


def _persist_parsed_file(
    db: Session,
    repository_id: str,
    file_model: RepoFile,
    parsed: ParsedFile,
    symbol_temp_map: dict[tuple[str, int], Symbol],
    parsed_symbols_by_file_id: dict[str, list[SymbolData]],
    content_by_file_id: dict[str, str],
) -> None:
    symbols = parsed.symbols
    local: dict[int, Symbol] = {}
    for symbol_data in symbols:
        symbol = Symbol(
            id=new_id(),
            repository_id=repository_id,
            file_id=file_model.id,
            name=symbol_data.name,
            qualified_name=symbol_data.qualified_name,
            symbol_type=symbol_data.symbol_type,
            language=parsed.language,
            start_line=symbol_data.start_line,
            end_line=symbol_data.end_line,
            start_col=symbol_data.start_col,
            end_col=symbol_data.end_col,
            signature=symbol_data.signature,
            docstring=symbol_data.docstring,
            decorators=symbol_data.decorators,
            parameters=symbol_data.parameters,
            return_type=symbol_data.return_type,
            modifiers=symbol_data.modifiers,
            bases=symbol_data.bases,
            confidence=symbol_data.confidence,
            metadata_json=symbol_data.metadata,
        )
        db.add(symbol)
        local[symbol_data.key] = symbol
        symbol_temp_map[(file_model.id, symbol_data.key)] = symbol
    db.flush()
    for symbol_data in symbols:
        symbol = local[symbol_data.key]
        if symbol_data.parent_key is not None and symbol_data.parent_key in local:
            symbol.parent_symbol_id = local[symbol_data.parent_key].id
    for import_record in parsed.imports:
        db.add(
            ImportRecord(
                repository_id=repository_id,
                file_id=file_model.id,
                module=import_record.module[:1024],
                imported_names=import_record.names,
                alias=import_record.alias,
                line=import_record.line,
                is_relative=import_record.is_relative,
                source_text=import_record.source_text,
            )
        )
    for call in parsed.calls:
        caller = local.get(call.caller_key) if call.caller_key is not None else None
        db.add(
            FunctionCall(
                repository_id=repository_id,
                file_id=file_model.id,
                caller_symbol_id=caller.id if caller else None,
                callee_name=call.name[:512],
                receiver=call.receiver,
                kind=call.kind,
                line=call.line,
                column=call.column,
                is_resolved=False,
                confidence="inferred",
            )
        )


def _persist_dependencies(
    db: Session,
    repository_id: str,
    imports: list[ImportRecord],
) -> int:
    grouped: dict[tuple, dict] = defaultdict(lambda: {"weight": 0, "external": False, "module": "", "line": None})
    for record in imports:
        if record.resolved_file_id:
            key = ("internal", record.file_id, record.resolved_file_id)
            grouped[key]["weight"] += 1
            grouped[key]["module"] = record.module
            grouped[key]["line"] = record.line
        elif record.is_external:
            key = ("external", record.file_id, record.module)
            grouped[key]["weight"] += 1
            grouped[key]["external"] = True
            grouped[key]["module"] = record.module
            grouped[key]["line"] = record.line
    internal = 0
    for key, info in grouped.items():
        if key[0] == "internal":
            db.add(
                Dependency(
                    repository_id=repository_id,
                    source_file_id=key[1],
                    target_file_id=key[2],
                    target_module=info["module"][:1024],
                    dependency_type="import",
                    is_external=False,
                    weight=max(1, info["weight"]),
                    confidence="confirmed",
                    evidence_line=info["line"],
                )
            )
            internal += 1
        else:
            db.add(
                Dependency(
                    repository_id=repository_id,
                    source_file_id=key[1],
                    target_file_id=None,
                    target_module=info["module"][:1024],
                    dependency_type="import",
                    is_external=True,
                    weight=max(1, info["weight"]),
                    confidence="confirmed",
                    evidence_line=info["line"],
                )
            )

    # Inheritance relationships resolved by unique class name.
    class_symbols = (
        db.query(Symbol)
        .filter(Symbol.repository_id == repository_id, Symbol.symbol_type == "class")
        .all()
    )
    by_name: dict[str, list[Symbol]] = defaultdict(list)
    for symbol in class_symbols:
        by_name[symbol.name.lower()].append(symbol)
    pairs = set()
    for symbol in class_symbols:
        for base in symbol.bases or []:
            simple = base.split("[")[0].split(".")[-1].strip()
            candidates = [item for item in by_name.get(simple.lower(), []) if item.file_id != symbol.file_id]
            if len(candidates) == 1:
                pairs.add((symbol.file_id, candidates[0].file_id))
    for source_file_id, target_file_id in pairs:
        db.add(
            Dependency(
                repository_id=repository_id,
                source_file_id=source_file_id,
                target_file_id=target_file_id,
                target_module="inheritance",
                dependency_type="inheritance",
                is_external=False,
                weight=1,
                confidence="inferred",
            )
        )
        internal += 1
    db.commit()
    return internal


def _persist_endpoints(
    db: Session,
    repository_id: str,
    endpoints,
    file_by_id: dict[str, RepoFile],
) -> int:
    symbol_map: dict[tuple[str, str], Symbol] = {}
    name_map: dict[str, list[Symbol]] = defaultdict(list)
    for symbol in db.query(Symbol).filter(Symbol.repository_id == repository_id).all():
        symbol_map[(symbol.file_id, symbol.name)] = symbol
        name_map[symbol.name.lower()].append(symbol)
    for endpoint in endpoints:
        handler = symbol_map.get((endpoint.file_id, endpoint.handler_name or ""))
        if handler is None and endpoint.handler_name:
            candidates = name_map.get(endpoint.handler_name.lower(), [])
            if len(candidates) == 1:
                handler = candidates[0]
        db.add(
            ApiEndpoint(
                repository_id=repository_id,
                file_id=endpoint.file_id,
                handler_symbol_id=handler.id if handler else None,
                method=endpoint.method,
                path=endpoint.path[:1024],
                framework=endpoint.framework,
                line=endpoint.line,
                handler_name=endpoint.handler_name,
                parameters=endpoint.parameters,
                request_model=endpoint.request_model,
                response_model=endpoint.response_model,
                auth_required=endpoint.auth_required,
                summary=endpoint.summary,
                confidence=endpoint.confidence,
                evidence=endpoint.evidence,
            )
        )
    db.commit()
    return len(endpoints)


def _persist_database_models(
    db: Session, repository_id: str, models, relationships
) -> int:
    model_ids: dict[str, str] = {}
    for model in models:
        model_id = new_id()
        model_ids[model.name.lower()] = model_id
        db.add(
            DatabaseModel(
                id=model_id,
                repository_id=repository_id,
                file_id=model.file_id,
                symbol_id=None,
                name=model.name,
                table_name=model.table_name,
                orm=model.orm,
                fields=[
                    {
                        "name": field.name,
                        "type": field.type,
                        "primary_key": field.primary_key,
                        "foreign_key": field.foreign_key,
                        "nullable": field.nullable,
                        "default": field.default,
                    }
                    for field in model.fields
                ],
                line=model.line,
                confidence=model.confidence,
                evidence=model.evidence,
            )
        )
    db.flush()
    for relationship in relationships:
        source_id = model_ids.get(relationship.source_model.lower())
        if source_id is None:
            continue
        target_id = model_ids.get((relationship.target_model or "").lower())
        db.add(
            DatabaseRelationship(
                repository_id=repository_id,
                source_model_id=source_id,
                target_model_id=target_id,
                target_name=relationship.target_model,
                relationship_type=relationship.relationship_type,
                field_name=relationship.field_name,
                confidence=relationship.confidence,
            )
        )
    db.commit()
    return len(models)


def _build_summary(
    repository: Repository,
    files: list[RepoFile],
    languages: Counter,
    frameworks: list[str],
    symbols_count: int,
    function_count: int,
    class_count: int,
    endpoint_count: int,
    model_count: int,
    entry_points: list[dict],
    components: list,
) -> str:
    language_list = ", ".join(
        f"{name} ({count} files)" for name, count in languages.most_common(4)
    )
    parts = [
        f"{repository.name} is a {repository.primary_language or 'multi-language'} repository "
        f"containing {len(files)} indexed files and {repository.line_count:,} lines of code."
    ]
    if language_list:
        parts.append(f"Languages: {language_list}.")
    if frameworks:
        parts.append(f"Detected frameworks and technologies: {', '.join(frameworks)}.")
    parts.append(
        f"Static analysis extracted {symbols_count} symbols, including {function_count} functions/methods "
        f"and {class_count} classes/structs, plus {endpoint_count} API endpoints and {model_count} database models."
    )
    if entry_points:
        parts.append(
            "Likely entry points include "
            + ", ".join(entry["path"] for entry in entry_points[:3])
            + "."
        )
    if components:
        top = sorted(components, key=lambda c: len(c.file_ids), reverse=True)[0]
        parts.append(
            f"The largest architectural area is {top.name.lower()} ({len(top.file_ids)} files)."
        )
    parts.append(
        "This summary is generated from indexed structure and framework detection, not from runtime execution."
    )
    return " ".join(parts)
