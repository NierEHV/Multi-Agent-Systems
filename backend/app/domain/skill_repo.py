from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from .base import BaseRepo, _new_id
from ..schemas import SkillDefinition, SkillDefinitionCreate


class SkillRepo(BaseRepo):
    def __init__(self, db_path, skills_root: Path, bundled_skills_root: Path, app_home: Path):
        super().__init__(db_path)
        self.skills_root = skills_root
        self.bundled_skills_root = bundled_skills_root
        self.app_home = app_home
        self.skills_root.mkdir(parents=True, exist_ok=True)

    def _iter_skill_roots(self) -> list[Path]:
        roots: list[Path] = []
        seen: set[str] = set()
        for root in (self.bundled_skills_root, self.skills_root):
            normalized = str(root.resolve())
            if normalized in seen:
                continue
            seen.add(normalized)
            roots.append(root)
        return roots

    def _resolve_skill_root_for_path(self, skill_dir: Path) -> Path:
        resolved = skill_dir.resolve()
        for root in self._iter_skill_roots():
            try:
                resolved.relative_to(root.resolve())
                return root
            except (OSError, ValueError):
                continue
        return self.skills_root

    def _row_to_skill(self, row) -> SkillDefinition:
        columns = set(row.keys())
        return SkillDefinition(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            instruction=row["instruction"],
            source_provider=row["source_provider"] if "source_provider" in columns else None,
            source_skill_id=row["source_skill_id"] if "source_skill_id" in columns else None,
            local_path=row["local_path"] if "local_path" in columns else None,
        )

    def _sanitize_skill_dirname(self, text: str) -> str:
        normalized = "".join(ch.lower() if ch.isalnum() else "-" for ch in text.strip())
        compact = "-".join(part for part in normalized.split("-") if part)
        return compact[:72] if compact else _new_id("skillpkg")

    def _find_existing_skill_dir(self, skill_id: str) -> Path | None:
        legacy_dir = self.skills_root / skill_id
        if (legacy_dir / "skill.json").exists():
            return legacy_dir

        for root in self._iter_skill_roots():
            for skill_json in root.rglob("skill.json"):
                try:
                    payload = json.loads(skill_json.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    continue
                if isinstance(payload, dict) and str(payload.get("id") or "").strip() == skill_id:
                    return skill_json.parent
        return None

    def _resolve_skill_dir(self, skill_id: str, name: str) -> Path:
        slug = self._sanitize_skill_dirname(name or skill_id)
        preferred = self.skills_root / f"{slug}__{skill_id}"

        existing = self._find_existing_skill_dir(skill_id)
        if existing is None:
            return preferred
        if existing == preferred:
            return existing

        is_legacy_name = existing.parent == self.skills_root and "__" not in existing.name
        if is_legacy_name and not preferred.exists():
            try:
                existing.rename(preferred)
                return preferred
            except OSError:
                return existing
        return existing

    def _safe_relpath(self, raw_path: str) -> Path | None:
        candidate = Path(raw_path.replace("\\", "/").strip())
        if candidate.is_absolute():
            return None
        clean_parts = []
        for part in candidate.parts:
            if part in ("", "."):
                continue
            if part == "..":
                return None
            clean_parts.append(part)
        if not clean_parts:
            return None
        return Path(*clean_parts)

    def _skill_file_path(self, skill_id: str, name: str) -> Path:
        return self._resolve_skill_dir(skill_id, name) / "skill.json"

    def _normalize_tool(self, tool: dict[str, Any] | None) -> dict[str, Any] | None:
        if not isinstance(tool, dict):
            return None

        raw_command = tool.get("command")
        if not isinstance(raw_command, list):
            return None
        command = [str(part).strip() for part in raw_command if str(part).strip()]
        if not command:
            return None

        input_schema = tool.get("input_schema")
        if not isinstance(input_schema, dict):
            input_schema = {
                "type": "object",
                "properties": {},
            }

        normalized: dict[str, Any] = {
            "name": str(tool.get("name") or "tool").strip() or "tool",
            "description": str(tool.get("description") or "").strip(),
            "input_schema": input_schema,
            "command": command,
            "timeout_seconds": int(tool.get("timeout_seconds") or 20),
        }
        input_mode = tool.get("input_mode")
        if isinstance(input_mode, str) and input_mode.strip():
            normalized["input_mode"] = input_mode.strip()
        default_output_dir = tool.get("default_output_dir")
        if isinstance(default_output_dir, str) and default_output_dir.strip():
            normalized["default_output_dir"] = default_output_dir.strip()
        return normalized

    def _read_existing_tool(self, skill_dir: Path) -> dict[str, Any] | None:
        skill_json = skill_dir / "skill.json"
        if not skill_json.exists():
            return None
        try:
            payload = json.loads(skill_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        tool = self._normalize_tool(payload.get("tool"))
        if tool is None:
            return None
        if self._is_legacy_stub_tool(skill_dir, tool):
            return None
        return tool

    def _is_legacy_stub_tool(self, skill_dir: Path, tool: dict[str, Any]) -> bool:
        command = tool.get("command")
        if not isinstance(command, list):
            return False
        normalized = [str(part).strip().lower() for part in command]
        if normalized != ["python", "tool.py"]:
            return False

        script_path = skill_dir / "tool.py"
        if not script_path.exists() or not script_path.is_file():
            return False
        try:
            content = script_path.read_text(encoding="utf-8")
        except OSError:
            return False
        markers = (
            "api.duckduckgo.com",
            "RelatedTopics",
            "Missing query",
        )
        return all(marker in content for marker in markers)

    def _write_skill_package_file(
        self,
        *,
        skill_id: str,
        name: str,
        description: str,
        instruction: str,
        source_provider: str | None,
        source_skill_id: str | None,
        local_path: str | None = None,
        tool: dict[str, Any] | None = None,
        package_files: dict[str, str] | None = None,
    ) -> None:
        skill_dir = self._resolve_skill_dir(skill_id, name)
        skill_dir.mkdir(parents=True, exist_ok=True)
        if isinstance(package_files, dict):
            for raw_path, content in package_files.items():
                if not isinstance(raw_path, str) or not isinstance(content, str):
                    continue
                safe_path = self._safe_relpath(raw_path)
                if safe_path is None:
                    continue
                if safe_path.as_posix().lower() == "skill.json":
                    continue
                target = skill_dir / safe_path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")

        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            skill_md.write_text(
                (
                    f"# {name[:80]}\n\n"
                    f"{description[:200]}\n\n"
                    "## Instruction\n\n"
                    f"{instruction}\n"
                ),
                encoding="utf-8",
            )

        payload: dict[str, Any] = {
            "id": skill_id,
            "name": name[:80],
            "description": description[:200],
            "instruction": instruction,
            "source_provider": source_provider,
            "source_skill_id": source_skill_id,
            "local_path": local_path or str(skill_dir),
        }
        normalized_tool = self._normalize_tool(tool)
        if normalized_tool is None:
            normalized_tool = self._read_existing_tool(skill_dir)
            if self._is_legacy_stub_tool(skill_dir, {"command": ["python", "tool.py"]}):
                try:
                    (skill_dir / "tool.py").unlink()
                except OSError:
                    pass
        if normalized_tool is not None:
            payload["tool"] = normalized_tool

        skill_json = self._skill_file_path(skill_id, name)
        skill_json.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _read_file_skill(self, skill_json: Path) -> SkillDefinition | None:
        try:
            payload = json.loads(skill_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None

        skill_id = str(payload.get("id") or "").strip()
        name = str(payload.get("name") or "").strip()
        description = str(payload.get("description") or "").strip()
        instruction = str(payload.get("instruction") or "").strip()
        if not (skill_id and name and description and instruction):
            return None

        tool = payload.get("tool")
        if not isinstance(tool, dict):
            tool = None

        raw_provider = payload.get("source_provider")
        source_provider = (
            str(raw_provider).strip()
            if raw_provider not in (None, "")
            else None
        )
        raw_source_skill = payload.get("source_skill_id")
        source_skill_id = (
            str(raw_source_skill).strip()
            if raw_source_skill not in (None, "")
            else None
        )
        raw_local_path = payload.get("local_path")
        local_path = (
            str(raw_local_path).strip()
            if raw_local_path not in (None, "")
            else str(skill_json.parent)
        )

        return SkillDefinition(
            id=skill_id,
            name=name[:80],
            description=description[:200],
            instruction=instruction,
            source_provider=source_provider,
            source_skill_id=source_skill_id,
            tool=tool,
            local_path=local_path,
        )

    def _parse_skill_frontmatter(self, markdown_text: str) -> tuple[str | None, str | None]:
        text = markdown_text.lstrip("﻿")
        if not text.startswith("---"):
            return None, None

        marker = "\n---"
        end = text.find(marker, 3)
        if end < 0:
            return None, None

        frontmatter = text[3:end].strip("\r\n")
        name: str | None = None
        description: str | None = None

        lines = frontmatter.splitlines()
        index = 0
        while index < len(lines):
            raw_line = lines[index]
            line = raw_line.strip()
            if not line or ":" not in line:
                index += 1
                continue
            key, value = line.split(":", 1)
            key = key.strip().lower()
            value = value.strip()

            if key == "name":
                if value:
                    name = value.strip("'\"")
                index += 1
                continue

            if key == "description":
                if value in {"|", ">", "|-", ">-"}:
                    block: list[str] = []
                    index += 1
                    while index < len(lines):
                        next_line = lines[index]
                        if not next_line.startswith(" ") and ":" in next_line:
                            break
                        block.append(next_line.strip())
                        index += 1
                    merged = " ".join(part for part in block if part).strip()
                    if merged:
                        description = merged
                    continue
                if value:
                    description = value.strip("'\"")
            index += 1

        return name, description

    def _read_markdown_skill(self, skill_md: Path) -> SkillDefinition | None:
        skill_dir = skill_md.parent
        if (skill_dir / "skill.json").exists():
            return None

        try:
            content = skill_md.read_text(encoding="utf-8")
        except OSError:
            return None

        parsed_name, parsed_description = self._parse_skill_frontmatter(content)

        skill_root = self._resolve_skill_root_for_path(skill_dir)
        relative = skill_dir.relative_to(skill_root).as_posix()
        stable_hash = hashlib.sha1(relative.encode("utf-8")).hexdigest()[:12]
        skill_id = f"local_{stable_hash}"

        folder_name = skill_dir.name.replace("_", " ").strip()
        inferred_name = re.sub(r"\s+", "-", folder_name).strip("-").lower() or f"local-skill-{stable_hash[:6]}"
        name = (parsed_name or inferred_name)[:80]

        description = (parsed_description or f"Local skill from {relative}")[:200]
        instruction = content.strip()
        if not instruction:
            return None
        tool = self._infer_local_tool(
            skill_dir=skill_dir,
            skill_id=skill_id,
            skill_name=name,
            description=description,
        )

        return SkillDefinition(
            id=skill_id,
            name=name,
            description=description,
            instruction=instruction,
            source_provider="local",
            source_skill_id=relative,
            tool=tool,
            local_path=str(skill_dir),
        )

    def _infer_local_tool(
        self,
        *,
        skill_dir: Path,
        skill_id: str,
        skill_name: str,
        description: str,
    ) -> dict[str, Any] | None:
        package_json = skill_dir / "package.json"
        package_payload: dict[str, Any] | None = None
        if package_json.exists():
            try:
                raw = json.loads(package_json.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    package_payload = raw
            except (OSError, json.JSONDecodeError):
                package_payload = None

        candidates: list[Path] = [
            skill_dir / "scripts" / "generate-v2.js",
            skill_dir / "scripts" / "generate-v2-demo.js",
            skill_dir / "scripts" / "generate.js",
            skill_dir / "scripts" / "search.sh",
            skill_dir / "scripts" / "run.js",
            skill_dir / "scripts" / "run.py",
            skill_dir / "scripts" / "run.sh",
            skill_dir / "run.js",
            skill_dir / "run.py",
            skill_dir / "run.sh",
        ]
        if package_payload:
            main_entry = package_payload.get("main")
            if isinstance(main_entry, str) and main_entry.strip():
                main_path = skill_dir / main_entry.strip()
                if main_path not in candidates:
                    candidates.insert(0, main_path)

        entry = next((path for path in candidates if path.exists() and path.is_file()), None)
        if entry is None:
            return None

        try:
            rel_entry = entry.relative_to(skill_dir).as_posix()
        except ValueError:
            rel_entry = entry.name

        suffix = entry.suffix.lower()
        if suffix in {".js", ".mjs", ".cjs"}:
            command = ["node", rel_entry]
            input_mode = "argv_content"
            input_schema: dict[str, Any] = {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "Main content or request text for this skill.",
                    },
                    "title": {
                        "type": "string",
                        "description": "Optional title for generated cards/documents.",
                    },
                    "output_dir": {
                        "type": "string",
                        "description": "Optional absolute or relative output directory.",
                    },
                    "single": {
                        "type": "boolean",
                        "description": "Optional single mode when supported by script.",
                    },
                    "with_images": {
                        "type": "boolean",
                        "description": "Optional image-generation mode when supported by script.",
                    },
                    "cards": {
                        "type": "integer",
                        "description": "Optional card count for generator scripts.",
                    },
                },
                "required": ["content"],
            }
        elif suffix == ".py":
            command = ["python", rel_entry]
            input_mode = "stdin_json"
            input_schema = {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "Main content or request text for this skill.",
                    },
                },
                "required": ["content"],
            }
        elif suffix == ".sh":
            command = ["bash", rel_entry]
            input_mode = "argv_json"
            input_schema = {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query text.",
                    },
                    "time_range": {
                        "type": "string",
                        "description": "Optional time range: day/week/month/year.",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Optional max result count.",
                    },
                    "include_domains": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional domain allowlist.",
                    },
                    "exclude_domains": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional domain denylist.",
                    },
                    "search_depth": {
                        "type": "string",
                        "description": "Optional depth: ultra-fast/fast/basic/advanced.",
                    },
                    "content": {
                        "type": "string",
                        "description": "Fallback content; mapped to query if query is absent.",
                    },
                },
                "required": ["query"],
            }
        else:
            return None

        default_output_dir = str((self.app_home / "generated" / skill_id).resolve())
        return {
            "name": f"{skill_name}-tool",
            "description": description or f"Run local skill {skill_name}",
            "input_schema": input_schema,
            "command": command,
            "timeout_seconds": 240,
            "input_mode": input_mode,
            "default_output_dir": default_output_dir,
        }

    def _load_file_skills(self) -> dict[str, SkillDefinition]:
        loaded: dict[str, SkillDefinition] = {}
        identity_owner: dict[str, str] = {}

        def register_skill(skill: SkillDefinition) -> None:
            if skill.id in loaded:
                loaded[skill.id] = skill
                return

            for identity_key in self._skill_identity_keys(skill):
                owner_id = identity_owner.get(identity_key)
                if owner_id and owner_id in loaded:
                    return

            loaded[skill.id] = skill
            for identity_key in self._skill_identity_keys(skill):
                identity_owner[identity_key] = skill.id

        for root in self._iter_skill_roots():
            for skill_json in root.rglob("skill.json"):
                skill = self._read_file_skill(skill_json)
                if skill is None:
                    continue
                register_skill(skill)
            for skill_md in root.rglob("SKILL.md"):
                markdown_skill = self._read_markdown_skill(skill_md)
                if markdown_skill is None:
                    continue
                register_skill(markdown_skill)
        return loaded

    def _normalize_skill_ref(self, value: str) -> str:
        return str(value).strip().replace("\\", "/").strip().lower()

    def _normalize_skill_local_path(self, value: str) -> str:
        raw = str(value or "").strip()
        if not raw:
            return ""
        try:
            return str(Path(raw).resolve()).replace("\\", "/").strip().lower()
        except OSError:
            return raw.replace("\\", "/").strip().lower()

    def _find_existing_skill_record(
        self,
        connection,
        *,
        source_provider: str | None = None,
        source_skill_id: str | None = None,
        local_path: str | None = None,
    ):
        provider = str(source_provider or "").strip()
        source_id = str(source_skill_id or "").strip()
        normalized_path = self._normalize_skill_local_path(local_path or "")

        if provider and source_id:
            row = connection.execute(
                """
                SELECT id, name, description, instruction, source_provider, source_skill_id, local_path
                FROM skills
                WHERE source_provider = ? AND source_skill_id = ?
                """,
                (provider, source_id),
            ).fetchone()
            if row is not None:
                return row

        if normalized_path:
            rows = connection.execute(
                """
                SELECT id, name, description, instruction, source_provider, source_skill_id, local_path
                FROM skills
                WHERE local_path IS NOT NULL
                """
            ).fetchall()
            for row in rows:
                if self._normalize_skill_local_path(str(row["local_path"] or "")) == normalized_path:
                    return row
        return None

    def _upsert_skill_record(
        self,
        connection,
        *,
        name: str,
        description: str,
        instruction: str,
        source_provider: str | None,
        source_skill_id: str | None,
        local_path: str | None,
    ) -> str:
        existing = self._find_existing_skill_record(
            connection,
            source_provider=source_provider,
            source_skill_id=source_skill_id,
            local_path=local_path,
        )
        normalized_path = str(local_path or "").strip() or None
        if existing is not None:
            connection.execute(
                """
                UPDATE skills
                SET name = ?, description = ?, instruction = ?, source_provider = ?, source_skill_id = ?, local_path = ?
                WHERE id = ?
                """,
                (
                    name[:80],
                    description[:200],
                    instruction,
                    source_provider,
                    source_skill_id,
                    normalized_path,
                    existing["id"],
                ),
            )
            return str(existing["id"])

        skill_id = _new_id("skill")
        connection.execute(
            """
            INSERT INTO skills (
                id, name, description, instruction, source_provider, source_skill_id, local_path
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                skill_id,
                name[:80],
                description[:200],
                instruction,
                source_provider,
                source_skill_id,
                normalized_path,
            ),
        )
        return skill_id

    def _skill_identity_keys(self, skill: SkillDefinition) -> set[str]:
        keys: set[str] = set()
        source_provider = str(skill.source_provider or "").strip().lower()
        source_skill_id = self._normalize_skill_ref(str(skill.source_skill_id or ""))
        if source_provider and source_skill_id:
            keys.add(f"source:{source_provider}:{source_skill_id}")

        local_path = self._normalize_skill_local_path(str(skill.local_path or ""))
        if local_path:
            keys.add(f"path:{local_path}")
        return keys

    def _skill_aliases(self, skill: SkillDefinition) -> set[str]:
        aliases: set[str] = set()
        aliases.add(self._normalize_skill_ref(skill.id))
        aliases.add(self._normalize_skill_ref(skill.name))

        if skill.source_skill_id:
            normalized_source = self._normalize_skill_ref(skill.source_skill_id)
            aliases.add(normalized_source)
            aliases.add(self._normalize_skill_ref(Path(normalized_source).name))

        local_path = str(skill.local_path or "").strip()
        if local_path:
            local_norm = self._normalize_skill_ref(local_path)
            aliases.add(local_norm)
            local_name = Path(local_path).name
            if local_name:
                aliases.add(self._normalize_skill_ref(local_name))
            for root in self._iter_skill_roots():
                try:
                    relative = Path(local_path).resolve().relative_to(root.resolve())
                    relative_norm = self._normalize_skill_ref(relative.as_posix())
                    aliases.add(relative_norm)
                    aliases.add(self._normalize_skill_ref(relative.name))
                    break
                except (OSError, ValueError):
                    continue

        return {alias for alias in aliases if alias}

    def _resolve_file_skill(
        self,
        skill_ref: str,
        file_skills: dict[str, SkillDefinition],
    ) -> SkillDefinition | None:
        raw = str(skill_ref or "").strip()
        if not raw:
            return None
        direct = file_skills.get(raw)
        if direct is not None:
            return direct

        normalized_ref = self._normalize_skill_ref(raw)
        for skill in file_skills.values():
            if normalized_ref in self._skill_aliases(skill):
                return skill
        return None

    def _migrate_and_clear_db_skills(self) -> None:
        with self._connect() as connection:
            skill_rows = connection.execute(
                """
                SELECT id, name, source_skill_id
                FROM skills
                """
            ).fetchall()

            if not skill_rows:
                return

            replacement_by_id: dict[str, str] = {}
            for row in skill_rows:
                skill_id = str(row["id"] or "").strip()
                if not skill_id:
                    continue
                source_skill_id = str(row["source_skill_id"] or "").strip()
                name = str(row["name"] or "").strip()
                replacement = source_skill_id or name
                if replacement:
                    replacement_by_id[skill_id] = replacement

            agent_rows = connection.execute(
                """
                SELECT id, skill_ids
                FROM agents
                """
            ).fetchall()
            for row in agent_rows:
                agent_id = str(row["id"] or "").strip()
                if not agent_id:
                    continue
                try:
                    raw_refs = json.loads(row["skill_ids"])
                except (TypeError, json.JSONDecodeError):
                    raw_refs = []
                if not isinstance(raw_refs, list):
                    raw_refs = []

                changed = False
                migrated_refs: list[str] = []
                seen: set[str] = set()
                for ref in raw_refs:
                    ref_text = str(ref or "").strip()
                    if not ref_text:
                        continue
                    migrated = replacement_by_id.get(ref_text, ref_text)
                    if migrated != ref_text:
                        changed = True
                    if migrated not in seen:
                        seen.add(migrated)
                        migrated_refs.append(migrated)

                if changed:
                    connection.execute(
                        """
                        UPDATE agents
                        SET skill_ids = ?
                        WHERE id = ?
                        """,
                        (json.dumps(migrated_refs), agent_id),
                    )

            connection.execute("DELETE FROM skills")

    def list_skills(self) -> list[SkillDefinition]:
        file_skills = self._load_file_skills()
        return sorted(file_skills.values(), key=lambda item: (item.name.lower(), item.id))

    def get_skill(self, skill_id: str) -> SkillDefinition | None:
        file_skills = self._load_file_skills()
        return self._resolve_file_skill(skill_id, file_skills)

    def get_skills_by_ids(self, skill_ids: list[str]) -> list[SkillDefinition]:
        if not skill_ids:
            return []
        file_skills = self._load_file_skills()
        found: list[SkillDefinition] = []
        seen: set[str] = set()
        for skill_ref in skill_ids:
            skill = self._resolve_file_skill(skill_ref, file_skills)
            if skill is None:
                continue
            if skill.id in seen:
                continue
            seen.add(skill.id)
            found.append(skill)
        return found

    def create_skill(self, payload: SkillDefinitionCreate) -> SkillDefinition:
        with self._connect() as connection:
            skill_id = self._upsert_skill_record(
                connection,
                name=payload.name,
                description=payload.description,
                instruction=payload.instruction,
                source_provider=None,
                source_skill_id=None,
                local_path=None,
            )
        skill = SkillDefinition(id=skill_id, **payload.model_dump())
        self._write_skill_package_file(
            skill_id=skill.id,
            name=skill.name,
            description=skill.description,
            instruction=skill.instruction,
            source_provider=None,
            source_skill_id=None,
            local_path=None,
            tool=None,
        )
        return skill

    def delete_skill(self, skill_id: str) -> bool:
        skill_dir = self._find_existing_skill_dir(skill_id)
        deleted = False
        with self._connect() as connection:
            cursor = connection.execute(
                """
                DELETE FROM skills
                WHERE id = ?
                """,
                (skill_id,),
            )
            deleted = cursor.rowcount > 0
        if skill_dir is not None and skill_dir.exists():
            try:
                import shutil
                shutil.rmtree(skill_dir)
                deleted = True
            except OSError:
                pass
        return deleted

    def upsert_marketplace_skills(
        self,
        source_provider: str,
        skills: list[dict[str, Any]],
    ) -> tuple[int, int]:
        imported = 0
        updated = 0

        with self._connect() as connection:
            for item in skills:
                source_skill_id = str(item.get("source_skill_id") or "").strip()
                name = str(item.get("name") or "").strip()
                description = str(item.get("description") or "").strip()
                instruction = str(item.get("instruction") or "").strip()
                tool = item.get("tool")
                if not isinstance(tool, dict):
                    tool = None
                package_files = item.get("package_files")
                if not isinstance(package_files, dict):
                    package_files = None

                if not (source_skill_id and name and description and instruction):
                    continue

                existing = self._find_existing_skill_record(
                    connection,
                    source_provider=source_provider,
                    source_skill_id=source_skill_id,
                    local_path=None,
                )
                skill_id = self._upsert_skill_record(
                    connection,
                    name=name,
                    description=description,
                    instruction=instruction,
                    source_provider=source_provider,
                    source_skill_id=source_skill_id,
                    local_path=None,
                )
                if existing:
                    self._write_skill_package_file(
                        skill_id=skill_id,
                        name=name,
                        description=description,
                        instruction=instruction,
                        source_provider=source_provider,
                        source_skill_id=source_skill_id,
                        local_path=None,
                        tool=tool,
                        package_files=package_files,
                    )
                    updated += 1
                    continue
                self._write_skill_package_file(
                    skill_id=skill_id,
                    name=name,
                    description=description,
                    instruction=instruction,
                    source_provider=source_provider,
                    source_skill_id=source_skill_id,
                    local_path=None,
                    tool=tool,
                    package_files=package_files,
                )
                imported += 1

        return imported, updated

    def install_skill_package(
        self,
        skill_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        instruction: str | None = None,
        tool: dict[str, Any] | None = None,
        package_files: dict[str, str] | None = None,
    ) -> SkillDefinition | None:
        existing = self.get_skill(skill_id)
        if existing is None:
            return None

        next_name = str(name or existing.name).strip() or existing.name
        next_description = str(description or existing.description).strip() or existing.description
        next_instruction = str(instruction or existing.instruction).strip() or existing.instruction

        with self._connect() as connection:
            canonical_skill_id = self._upsert_skill_record(
                connection,
                name=next_name,
                description=next_description,
                instruction=next_instruction,
                source_provider=existing.source_provider,
                source_skill_id=existing.source_skill_id,
                local_path=existing.local_path,
            )

        self._write_skill_package_file(
            skill_id=canonical_skill_id,
            name=next_name,
            description=next_description,
            instruction=next_instruction,
            source_provider=existing.source_provider,
            source_skill_id=existing.source_skill_id,
            local_path=existing.local_path,
            tool=tool,
            package_files=package_files,
        )
        return self.get_skill(canonical_skill_id)

    def seed_skill_templates(self) -> None:
        template_specs = [
            SkillDefinitionCreate(
                name="Structured Reasoning",
                description="Break down complex problems step-by-step.",
                instruction=(
                    "When solving complex problems:\n"
                    "1. Restate the problem in your own words\n"
                    "2. Identify key constraints and assumptions\n"
                    "3. Break the problem into manageable sub-problems\n"
                    "4. Solve each sub-problem systematically\n"
                    "5. Combine solutions and verify correctness\n"
                    "6. Reflect on edge cases and potential issues"
                ),
            ),
            SkillDefinitionCreate(
                name="Code Review",
                description="Review code for quality, safety, and best practices.",
                instruction=(
                    "When reviewing code:\n"
                    "1. Understand the purpose and context of the changes\n"
                    "2. Check for correctness: edge cases, error handling, logic flaws\n"
                    "3. Check for security: injection, auth, data exposure\n"
                    "4. Check for maintainability: naming, comments, complexity\n"
                    "5. Check for performance: unnecessary work, resource leaks\n"
                    "6. Provide actionable, constructive feedback"
                ),
            ),
            SkillDefinitionCreate(
                name="Teaching Mode",
                description="Explain concepts clearly with examples and analogies.",
                instruction=(
                    "When teaching a concept:\n"
                    "1. Start with the 'why' — why does this concept matter?\n"
                    "2. Provide intuition before formal definitions\n"
                    "3. Use analogies and real-world examples\n"
                    "4. Show concrete code or visual examples\n"
                    "5. Anticipate common misconceptions and address them\n"
                    "6. End with a summary and practical exercise"
                ),
            ),
            SkillDefinitionCreate(
                name="Risk Review",
                description="Identify project risks and suggest mitigation strategies.",
                instruction=(
                    "When reviewing risks:\n"
                    "1. Identify technical risks: dependencies, performance, scalability\n"
                    "2. Identify process risks: timeline, resource, communication gaps\n"
                    "3. Prioritize risks by impact and likelihood\n"
                    "4. For each risk, propose concrete mitigation steps\n"
                    "5. Define early warning signs to monitor\n"
                    "6. Suggest contingency plans for high-impact risks"
                ),
            ),
            SkillDefinitionCreate(
                name="Find Skills",
                description="Search and discover reusable AI agent skills from SkillHub.",
                instruction=(
                    "When the user needs to find or discover skills:\n"
                    "1. Direct them to browse available skills at https://www.skillhub.cn/skills/find-skills\n"
                    "2. Skills can provide specialized capabilities for agents\n"
                    "3. Skills are installed by downloading the skill package\n"
                    "4. After installation, skills can be assigned to agents and will appear in the agent's system prompt\n"
                    "5. Each skill provides step-by-step instructions that guide agent behavior"
                ),
            ),
        ]
        existing = self.list_skills()
        existing_names = {s.name for s in existing}
        for template in template_specs:
            if template.name not in existing_names:
                self.create_skill(template)
