from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.services.api_detection_service import SourceUnit


@dataclass
class FieldData:
    name: str
    type: str | None = None
    primary_key: bool = False
    foreign_key: str | None = None
    nullable: bool | None = None
    default: str | None = None


@dataclass
class ModelData:
    file_id: str
    name: str
    orm: str
    line: int
    table_name: str | None = None
    fields: list[FieldData] = field(default_factory=list)
    confidence: str = "confirmed"
    evidence: dict = field(default_factory=dict)


@dataclass
class RelationshipData:
    source_model: str
    target_model: str | None
    relationship_type: str
    field_name: str | None = None
    confidence: str = "inferred"


def _body(unit: SourceUnit, symbol) -> str:
    lines = unit.content.splitlines()
    return "\n".join(lines[symbol.start_line - 1 : symbol.end_line])


def _balanced_call(text: str, open_paren_index: int) -> str:
    depth = 0
    for index in range(open_paren_index, min(len(text), open_paren_index + 4000)):
        char = text[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[open_paren_index + 1 : index]
    return text[open_paren_index + 1 : open_paren_index + 500]


def _first_type_token(args: str) -> str | None:
    for part in args.split(","):
        part = part.strip()
        if not part or "=" in part:
            continue
        if part.startswith(("primary_key", "nullable", "index", "default", "unique", "ForeignKey")):
            continue
        return part[:120]
    return None


def detect_sqlalchemy(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if unit.language != "python":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            body = _body(unit, symbol)
            bases = " ".join(symbol.bases or [])
            is_model = bool(re.search(r"\b(Base|DeclarativeBase|AsyncAttrs)\b", bases)) or "__tablename__" in body or "mapped_column(" in body
            if not is_model or not re.search(r"(Column|mapped_column)\s*\(", body):
                continue
            table_match = re.search(r"__tablename__\s*=\s*[\"']([^\"']+)", body)
            fields: list[FieldData] = []
            for match in re.finditer(
                r"(?m)^\s{4,}(\w+)\s*(?::\s*Mapped\[([^\]]+)\])?\s*=\s*(?:db\.|database\.)?(?:Column|mapped_column)\s*\(",
                body,
            ):
                args = _balanced_call(body, body.find("(", match.end() - 1))
                annotation = (match.group(2) or "").strip()
                field_type = _first_type_token(args) or annotation or None
                if field_type and field_type.lower().startswith(("mapped", "column")):
                    field_type = annotation or None
                fk_match = re.search(r"ForeignKey\s*\(\s*[\"']([^\"']+)", args)
                fields.append(
                    FieldData(
                        name=match.group(1),
                        type=field_type,
                        primary_key="primary_key=True" in args.replace(" ", ""),
                        foreign_key=fk_match.group(1) if fk_match else None,
                        nullable=False if "nullable=False" in args.replace(" ", "") else (True if "nullable=True" in args.replace(" ", "") else None),
                        default=(re.search(r"default=([^,\)]+)", args).group(1).strip() if re.search(r"default=([^,\)]+)", args) else None),
                    )
                )
            for match in re.finditer(r"(?m)^\s{4,}(\w+)\s*=\s*relationship\s*\(\s*[\"']([^\"']+)", body):
                relationships.append(
                    RelationshipData(
                        source_model=symbol.name,
                        target_model=match.group(2),
                        relationship_type="association",
                        field_name=match.group(1),
                        confidence="inferred",
                    )
                )
            if fields or table_match:
                models.append(
                    ModelData(
                        file_id=unit.file_id,
                        name=symbol.name,
                        table_name=table_match.group(1) if table_match else None,
                        orm="SQLAlchemy",
                        line=symbol.start_line,
                        fields=fields,
                        confidence="confirmed",
                        evidence={"bases": symbol.bases, "fieldCount": len(fields)},
                    )
                )
    return models, relationships


def detect_django(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if unit.language != "python":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            bases = " ".join(symbol.bases or [])
            if not re.search(r"\b(models\.Model|Model)\b", bases):
                continue
            body = _body(unit, symbol)
            table_match = re.search(r"db_table\s*=\s*[\"']([^\"']+)", body)
            fields: list[FieldData] = []
            for match in re.finditer(
                r"(?m)^\s{4,}(\w+)\s*=\s*models\.(\w+)\s*\((.*?)\)\s*(?:\n|$)",
                body,
            ):
                field_type = match.group(2)
                args = match.group(3)
                fk = None
                rel_type = None
                if field_type in ("ForeignKey", "OneToOneField"):
                    target = re.search(r"[\"']([\w\.]+)[\"']", args)
                    fk = target.group(1) if target else None
                    rel_type = "many_to_one" if field_type == "ForeignKey" else "one_to_one"
                elif field_type == "ManyToManyField":
                    target = re.search(r"[\"']([\w\.]+)[\"']", args)
                    fk = target.group(1) if target else None
                    rel_type = "many_to_many"
                fields.append(
                    FieldData(
                        name=match.group(1),
                        type=field_type,
                        primary_key="primary_key=True" in args.replace(" ", ""),
                        foreign_key=fk,
                        nullable=True if "null=True" in args.replace(" ", "") else False,
                        default=None,
                    )
                )
                if rel_type and fk:
                    relationships.append(
                        RelationshipData(
                            source_model=symbol.name,
                            target_model=fk.rsplit(".", 1)[-1],
                            relationship_type=rel_type,
                            field_name=match.group(1),
                            confidence="confirmed",
                        )
                    )
            if fields:
                models.append(
                    ModelData(
                        file_id=unit.file_id,
                        name=symbol.name,
                        table_name=table_match.group(1) if table_match else None,
                        orm="Django ORM",
                        line=symbol.start_line,
                        fields=fields,
                        confidence="confirmed",
                        evidence={"bases": symbol.bases},
                    )
                )
    return models, relationships


PRISMA_MODEL = re.compile(r"model\s+(\w+)\s*\{([^}]*)\}", re.DOTALL)


def detect_prisma(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if not unit.path.endswith("schema.prisma"):
            continue
        names = {match.group(1) for match in PRISMA_MODEL.finditer(unit.content)}
        for match in PRISMA_MODEL.finditer(unit.content):
            name = match.group(1)
            block = match.group(2)
            table_match = re.search(r"@@map\s*\(\s*[\"']([^\"']+)", block)
            fields: list[FieldData] = []
            for line in block.splitlines():
                line = line.strip()
                if not line or line.startswith("//") or line.startswith("@@"):
                    continue
                field_match = re.match(r"(\w+)\s+(\w+)(\[\])?(\?)?(.*)$", line)
                if not field_match:
                    continue
                field_name = field_match.group(1)
                field_type = field_match.group(2)
                attrs = field_match.group(5) or ""
                is_relation = field_type in names
                fk = None
                rel_type = None
                if is_relation:
                    fk = field_type
                    if field_match.group(3):
                        rel_type = "many_to_many"
                    elif re.search(r"@relation", attrs):
                        rel_type = "many_to_one"
                    else:
                        rel_type = "association"
                fields.append(
                    FieldData(
                        name=field_name,
                        type=field_type + ("[]" if field_match.group(3) else ""),
                        primary_key="@id" in attrs,
                        foreign_key=fk,
                        nullable=bool(field_match.group(4)),
                        default=(re.search(r"@default\(([^)]*)\)", attrs).group(1) if re.search(r"@default\(([^)]*)\)", attrs) else None),
                    )
                )
                if rel_type:
                    relationships.append(
                        RelationshipData(
                            source_model=name,
                            target_model=fk,
                            relationship_type=rel_type,
                            field_name=field_name,
                            confidence="confirmed",
                        )
                    )
            if fields:
                models.append(
                    ModelData(
                        file_id=unit.file_id,
                        name=name,
                        table_name=table_match.group(1) if table_match else None,
                        orm="Prisma",
                        line=unit.content.count("\n", 0, match.start()) + 1,
                        fields=fields,
                        confidence="confirmed",
                        evidence={"source": unit.path},
                    )
                )
    return models, relationships


DEFINE_CALL = re.compile(r"sequelize\.define\s*\(\s*[\"'](\w+)[\"']\s*,\s*\{", re.IGNORECASE)
RELATION_CALL = re.compile(r"(\w+)\.(hasMany|belongsTo|hasOne|belongsToMany)\s*\(\s*(\w+)", re.IGNORECASE)


def detect_sequelize(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if unit.language not in ("javascript", "typescript"):
            continue
        for match in DEFINE_CALL.finditer(unit.content):
            open_index = unit.content.find("{", match.start())
            block = _balanced_braces(unit.content, open_index)
            fields: list[FieldData] = []
            depth = 0
            for line in block.splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("//"):
                    continue
                if depth == 0:
                    field_match = re.match(r"(\w+)\s*:\s*\{?.*?(?:(DataTypes|Sequelize)\.(\w+))?", stripped)
                    if field_match and not stripped.startswith(("}", "return")):
                        type_match = re.search(r"(?:DataTypes|Sequelize)\.(\w+)", stripped)
                        fields.append(
                            FieldData(
                                name=field_match.group(1),
                                type=type_match.group(1) if type_match else None,
                                primary_key="primaryKey" in stripped.replace(" ", "") and "true" in stripped,
                                nullable="allowNull:false" in stripped.replace(" ", ""),
                            )
                        )
                depth += stripped.count("{") - stripped.count("}")
            models.append(
                ModelData(
                    file_id=unit.file_id,
                    name=match.group(1),
                    table_name=match.group(1),
                    orm="Sequelize",
                    line=unit.content.count("\n", 0, match.start()) + 1,
                    fields=fields,
                    confidence="inferred",
                    evidence={"pattern": "sequelize.define"},
                )
            )
        for match in RELATION_CALL.finditer(unit.content):
            relationships.append(
                RelationshipData(
                    source_model=match.group(1),
                    target_model=match.group(3),
                    relationship_type={
                        "hasMany": "one_to_many",
                        "belongsTo": "many_to_one",
                        "hasOne": "one_to_one",
                        "belongsToMany": "many_to_many",
                    }[match.group(2)],
                    confidence="inferred",
                )
            )
    return models, relationships


def _balanced_braces(text: str, open_index: int) -> str:
    depth = 0
    for index in range(open_index, min(len(text), open_index + 20000)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[open_index + 1 : index]
    return text[open_index + 1 : open_index + 5000]


class_decorator = re.compile(r"@(Entity|Table)\s*\(([^)]*)\)")


def detect_typeorm(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if unit.language not in ("typescript", "javascript"):
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            decorators = " ".join(symbol.decorators or [])
            if "@Entity" not in decorators:
                continue
            table_match = re.search(r"@Entity\s*\(\s*[\"']([^\"']+)", decorators)
            body = _body(unit, symbol)
            lines = body.splitlines()
            fields: list[FieldData] = []
            pending: list[str] = []
            for line in lines:
                stripped = line.strip()
                if stripped.startswith("@"):
                    pending.append(stripped)
                    continue
                prop_match = re.match(
                    r"(?:public|private|protected|readonly)?\s*(\w+)\s*[!?]?\s*:\s*([\w<>\[\], |]+)", stripped
                )
                if not prop_match or not pending:
                    pending = []
                    continue
                prop_name = prop_match.group(1)
                prop_type = prop_match.group(2).strip()
                decorator_text = " ".join(pending)
                relation_match = re.search(r"@(ManyToOne|OneToMany|OneToOne|ManyToMany)\s*\(\s*\(\)\s*=>\s*(\w+)", decorator_text)
                pk = "@PrimaryGeneratedColumn" in decorator_text or "@PrimaryColumn" in decorator_text
                nullable = "nullable:true" in decorator_text.replace(" ", "")
                fk = None
                rel_type = None
                if relation_match:
                    fk = relation_match.group(2)
                    rel_type = {
                        "ManyToOne": "many_to_one",
                        "OneToMany": "one_to_many",
                        "OneToOne": "one_to_one",
                        "ManyToMany": "many_to_many",
                    }[relation_match.group(1)]
                    relationships.append(
                        RelationshipData(
                            source_model=symbol.name,
                            target_model=fk,
                            relationship_type=rel_type,
                            field_name=prop_name,
                            confidence="confirmed",
                        )
                    )
                if "@Column" in decorator_text or pk or relation_match:
                    fields.append(
                        FieldData(
                            name=prop_name,
                            type=prop_type,
                            primary_key=pk,
                            foreign_key=fk,
                            nullable=nullable,
                        )
                    )
                pending = []
            models.append(
                ModelData(
                    file_id=unit.file_id,
                    name=symbol.name,
                    table_name=table_match.group(1) if table_match else None,
                    orm="TypeORM",
                    line=symbol.start_line,
                    fields=fields,
                    confidence="confirmed",
                    evidence={"decorator": "@Entity"},
                )
            )
    return models, relationships


def detect_jpa(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if unit.language != "java":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            decorators = " ".join(symbol.decorators or [])
            if "@Entity" not in decorators:
                continue
            table_match = re.search(r"@Table\s*\(([^)]*)\)", decorators)
            table_name = None
            if table_match:
                name_match = re.search(r"name\s*=\s*[\"']([^\"']+)", table_match.group(1))
                table_name = name_match.group(1) if name_match else None
            body = _body(unit, symbol)
            fields: list[FieldData] = []
            pending: list[str] = []
            for line in body.splitlines():
                stripped = line.strip()
                if stripped.startswith("@"):
                    pending.append(stripped)
                    continue
                field_match = re.match(
                    r"(?:private|protected|public)\s+(?:final\s+)?([\w<>\[\], ?]+)\s+(\w+)\s*(?:=|;)", stripped
                )
                if not field_match or not pending:
                    pending = []
                    continue
                annotations = " ".join(pending)
                if "@Transient" in annotations:
                    pending = []
                    continue
                field_type = field_match.group(1)
                field_name = field_match.group(2)
                column_name = re.search(r"@Column\s*\([^)]*name\s*=\s*[\"']([^\"']+)", annotations)
                pk = "@Id" in annotations or "@EmbeddedId" in annotations
                nullable = None
                if "nullable = false" in annotations or "nullable=false" in annotations:
                    nullable = False
                relation_match = re.search(r"@(ManyToOne|OneToMany|OneToOne|ManyToMany)\b", annotations)
                fk = None
                if relation_match:
                    fk = field_type.replace("List<", "").replace("Set<", "").replace(">", "").strip()
                    relationships.append(
                        RelationshipData(
                            source_model=symbol.name,
                            target_model=fk,
                            relationship_type={
                                "ManyToOne": "many_to_one",
                                "OneToMany": "one_to_many",
                                "OneToOne": "one_to_one",
                                "ManyToMany": "many_to_many",
                            }[relation_match.group(1)],
                            field_name=column_name.group(1) if column_name else field_name,
                            confidence="confirmed",
                        )
                    )
                fields.append(
                    FieldData(
                        name=column_name.group(1) if column_name else field_name,
                        type=field_type,
                        primary_key=pk,
                        foreign_key=fk,
                        nullable=nullable,
                    )
                )
                pending = []
            models.append(
                ModelData(
                    file_id=unit.file_id,
                    name=symbol.name,
                    table_name=table_name,
                    orm="Hibernate / JPA",
                    line=symbol.start_line,
                    fields=fields,
                    confidence="confirmed",
                    evidence={"decorator": "@Entity"},
                )
            )
    return models, relationships


def detect_eloquent(units: list[SourceUnit]) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for unit in units:
        if unit.language != "php":
            continue
        for symbol in unit.symbols:
            if symbol.symbol_type != "class":
                continue
            bases = " ".join(symbol.bases or [])
            body = _body(unit, symbol)
            if not re.search(r"\bModel\b", bases) and "/Models/" not in f"/{unit.path}":
                continue
            if "hasMany(" not in body and "belongsTo(" not in body and "$table" not in body and "$fillable" not in body and "Model" not in bases:
                continue
            table_match = re.search(r"\$table\s*=\s*[\"']([^\"']+)", body)
            fields: list[FieldData] = []
            fillable = re.search(r"\$fillable\s*=\s*\[([^\]]*)\]", body, re.DOTALL)
            if fillable:
                for field_name in re.findall(r"[\"'](\w+)[\"']", fillable.group(1)):
                    fields.append(FieldData(name=field_name, type=None, nullable=None))
            casts = re.search(r"\$casts\s*=\s*\[([^\]]*)\]", body, re.DOTALL)
            if casts:
                for field_name, cast_type in re.findall(r"[\"'](\w+)[\"']\s*=>\s*[\"']([\w:]+)[\"']", casts.group(1)):
                    for existing in fields:
                        if existing.name == field_name:
                            existing.type = cast_type
            for match in re.finditer(
                r"function\s+(\w+)\s*\([^)]*\)\s*(?::\s*[\w\\]+)?\s*\{[^}]*?return\s+\$this->(hasMany|belongsTo|hasOne|belongsToMany)\s*\(\s*([A-Za-z_\\]+)::class",
                body,
                re.DOTALL,
            ):
                relationships.append(
                    RelationshipData(
                        source_model=symbol.name,
                        target_model=match.group(3).rsplit("\\", 1)[-1],
                        relationship_type={
                            "hasMany": "one_to_many",
                            "belongsTo": "many_to_one",
                            "hasOne": "one_to_one",
                            "belongsToMany": "many_to_many",
                        }[match.group(2)],
                        field_name=match.group(1),
                        confidence="confirmed",
                    )
                )
            models.append(
                ModelData(
                    file_id=unit.file_id,
                    name=symbol.name,
                    table_name=table_match.group(1) if table_match else None,
                    orm="Laravel Eloquent",
                    line=symbol.start_line,
                    fields=fields,
                    confidence="confirmed" if table_match or fields else "inferred",
                    evidence={"bases": symbol.bases, "fillable": bool(fillable)},
                )
            )
    return models, relationships


def detect_database_models(
    units: list[SourceUnit],
) -> tuple[list[ModelData], list[RelationshipData]]:
    models: list[ModelData] = []
    relationships: list[RelationshipData] = []
    for detector in (detect_sqlalchemy, detect_django, detect_prisma, detect_sequelize, detect_typeorm, detect_jpa, detect_eloquent):
        try:
            result_models, result_relationships = detector(units)
            models.extend(result_models)
            relationships.extend(result_relationships)
        except Exception:
            continue
    dedup: dict[tuple[str, str], ModelData] = {}
    for model in models:
        key = (model.file_id, model.name)
        existing = dedup.get(key)
        if existing is None or len(model.fields) > len(existing.fields):
            dedup[key] = model
    final = list(dedup.values())
    by_name = {model.name.lower(): model for model in final}
    for relationship in relationships:
        if relationship.target_model:
            target = by_name.get(relationship.target_model.lower())
            if target is not None:
                relationship.target_model = target.name
            else:
                table_target = next(
                    (m for m in final if (m.table_name or "").lower() == relationship.target_model.lower()),
                    None,
                )
                if table_target:
                    relationship.target_model = table_target.name
    dedup_rel: dict[tuple, RelationshipData] = {}
    for relationship in relationships:
        key = (
            relationship.source_model,
            relationship.target_model,
            relationship.field_name,
            relationship.relationship_type,
        )
        dedup_rel.setdefault(key, relationship)
    return sorted(final, key=lambda m: (m.name.lower())), list(dedup_rel.values())
