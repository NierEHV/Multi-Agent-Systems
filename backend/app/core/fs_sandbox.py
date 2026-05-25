from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .prompts import extract_query_tokens
from ..settings_bridge import settings


def workspace_root() -> Path:
    return Path(settings.PROJECT_ROOT).resolve()


def desktop_candidates() -> list[Path]:
    candidates: list[Path] = []
    home = Path.home()
    candidates.append(home / "Desktop")
    candidates.append(home / "OneDrive" / "Desktop")

    userprofile = str(os.getenv("USERPROFILE") or "").strip()
    if userprofile:
        candidates.append(Path(userprofile) / "Desktop")

    one_drive = (
        str(os.getenv("OneDrive") or "").strip()
        or str(os.getenv("OneDriveConsumer") or "").strip()
        or str(os.getenv("OneDriveCommercial") or "").strip()
    )
    if one_drive:
        candidates.append(Path(one_drive) / "Desktop")

    deduped: list[Path] = []
    seen: set[str] = set()
    for item in candidates:
        try:
            key = str(item.resolve())
        except OSError:
            key = str(item)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def known_folder_candidates(canonical: str) -> list[Path]:
    home = Path.home()
    userprofile = Path(str(os.getenv("USERPROFILE") or "").strip()) if str(os.getenv("USERPROFILE") or "").strip() else None
    one_drive = (
        str(os.getenv("OneDrive") or "").strip()
        or str(os.getenv("OneDriveConsumer") or "").strip()
        or str(os.getenv("OneDriveCommercial") or "").strip()
    )
    one_drive_path = Path(one_drive) if one_drive else None

    if canonical == "desktop":
        return desktop_candidates()

    folder_name_map = {
        "downloads": "Downloads",
        "documents": "Documents",
        "pictures": "Pictures",
        "videos": "Videos",
        "music": "Music",
    }
    folder_name = folder_name_map.get(canonical)
    if not folder_name:
        return []

    candidates: list[Path] = [home / folder_name]
    if userprofile is not None:
        candidates.append(userprofile / folder_name)
    if one_drive_path is not None:
        candidates.append(one_drive_path / folder_name)

    deduped: list[Path] = []
    seen: set[str] = set()
    for item in candidates:
        try:
            key = str(item.resolve())
        except OSError:
            key = str(item)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def allowed_filesystem_roots() -> list[Path]:
    roots: list[Path] = [workspace_root()]

    allow_desktop = coerce_bool(
        os.getenv("AGENT_FS_ALLOW_DESKTOP", "1"),
        default=True,
    )
    allow_user_folders = coerce_bool(
        os.getenv("AGENT_FS_ALLOW_USER_FOLDERS", "1"),
        default=True,
    )
    if allow_desktop:
        for d in desktop_candidates():
            if d.exists() and d.is_dir():
                roots.append(d.resolve())
    if allow_user_folders:
        for canonical in ("downloads", "documents", "pictures", "videos", "music"):
            for candidate in known_folder_candidates(canonical):
                if candidate.exists() and candidate.is_dir():
                    roots.append(candidate.resolve())

    extra = str(os.getenv("AGENT_FS_ALLOWED_ROOTS", "") or "").strip()
    if extra:
        for token in re.split(r"[;\r\n]+", extra):
            part = token.strip()
            if not part:
                continue
            candidate = Path(part).expanduser()
            if not candidate.is_absolute():
                candidate = workspace_root() / candidate
            if candidate.exists() and candidate.is_dir():
                roots.append(candidate.resolve())

    deduped: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(root)
    return deduped


def is_in_allowed_roots(target: Path) -> bool:
    resolved = target.resolve()
    for root in allowed_filesystem_roots():
        try:
            resolved.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def resolve_special_path_alias(raw_path: str) -> Path | None:
    normalized = str(raw_path or "").strip().replace("\\", "/")
    if not normalized:
        return None

    desktop_aliases = {"desktop", "桌面", "我的桌面", "~/desktop", "~\\desktop"}
    lowered = normalized.lower()
    if lowered in desktop_aliases:
        candidates = desktop_candidates()
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return candidates[0] if candidates else None

    desktop_prefixes = ("desktop/", "桌面/", "我的桌面/")
    for prefix in desktop_prefixes:
        if lowered.startswith(prefix):
            tail = normalized[len(prefix):]
            candidates = desktop_candidates()
            if not candidates:
                return None
            base = next((item for item in candidates if item.exists()), candidates[0])
            return base / Path(tail)
    return None


def root_label_aliases(root: Path) -> set[str]:
    aliases = {str(root.name or "").strip().lower()}
    normalized_root = root.resolve()
    folder_alias_map: dict[str, tuple[str, ...]] = {
        "desktop": ("desktop", "桌面", "我的桌面"),
        "downloads": ("downloads", "download", "下载"),
        "documents": ("documents", "document", "docs", "文档"),
        "pictures": ("pictures", "picture", "images", "photos", "图片", "照片"),
        "videos": ("videos", "video", "影片", "视频"),
        "music": ("music", "audio", "歌曲", "音乐"),
    }
    for canonical, labels in folder_alias_map.items():
        for candidate in known_folder_candidates(canonical):
            try:
                if candidate.resolve() == normalized_root:
                    aliases.update(label.lower() for label in labels)
                    break
            except OSError:
                continue
    aliases.discard("")
    return aliases


def resolve_root_label_target(raw_path: str) -> Path | None:
    normalized = str(raw_path or "").strip().replace("\\", "/")
    if not normalized or normalized.startswith("/") or normalized.startswith("~"):
        return None

    head, _, tail = normalized.partition("/")
    lowered_head = head.strip().lower()
    if not lowered_head:
        return None

    for root in allowed_filesystem_roots():
        aliases = root_label_aliases(root)
        if lowered_head not in aliases:
            continue
        if tail.strip():
            return root / Path(tail)
        return root
    return None


def workspace_relative(target: Path) -> str:
    resolved = target.resolve()
    ws_root = workspace_root()
    for root in allowed_filesystem_roots():
        try:
            relative = resolved.relative_to(root).as_posix()
        except ValueError:
            continue
        if root == ws_root:
            return relative or "."
        root_label = root.name or str(root)
        return f"{root_label}/{relative}" if relative else root_label
    return str(resolved)


def resolve_workspace_target(raw_path: Any) -> Path:
    path_text = str(raw_path or "").strip()
    if not path_text:
        raise ValueError("Path is required.")

    alias_target = resolve_special_path_alias(path_text)
    root_label_target = None if alias_target is not None else resolve_root_label_target(path_text)
    candidate = alias_target if alias_target is not None else root_label_target if root_label_target is not None else Path(path_text).expanduser()
    if not candidate.is_absolute():
        candidate = workspace_root() / candidate
    resolved = candidate.resolve()
    if not is_in_allowed_roots(resolved):
        allowed = ", ".join(str(item) for item in allowed_filesystem_roots())
        raise ValueError(f"Path is outside allowed roots. Allowed roots: {allowed}")
    return resolved


def known_folder_query_aliases(text: str) -> list[str]:
    lowered = str(text or "").lower()
    aliases: list[str] = []
    mapping: dict[str, tuple[str, ...]] = {
        "desktop": ("desktop", "桌面"),
        "downloads": ("downloads", "download", "下载"),
        "documents": ("documents", "document", "docs", "文档", "文件"),
        "pictures": ("pictures", "picture", "images", "photos", "图片", "照片"),
        "videos": ("videos", "video", "影片", "视频"),
        "music": ("music", "audio", "歌曲", "音乐"),
    }
    for canonical, keys in mapping.items():
        if any(key in lowered for key in keys):
            aliases.append(canonical)
    return aliases


def extract_path_query_terms(text: str) -> list[str]:
    raw = str(text or "").strip()
    terms: list[str] = []
    if raw:
        terms.append(raw)
    for item in extract_query_tokens(raw):
        terms.append(item)
    terms.extend(known_folder_query_aliases(raw))
    deduped: list[str] = []
    seen: set[str] = set()
    for item in terms:
        value = str(item or "").strip()
        if not value:
            continue
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(value)
    return deduped


def search_paths(
    *,
    query: str,
    base_path: Any = ".",
    recursive: bool = True,
    include_hidden: bool = False,
    max_results: int = 40,
    path_type: str = "any",
    max_depth: int = 6,
) -> list[Path]:
    normalized_type = str(path_type or "any").strip().lower()
    if normalized_type not in {"any", "file", "dir"}:
        normalized_type = "any"

    max_results = coerce_int(max_results, 40, minimum=1, maximum=200)
    max_depth = coerce_int(max_depth, 6, minimum=0, maximum=20)

    roots: list[Path]
    base_text = str(base_path or "").strip()
    if not base_text or base_text == ".":
        roots = allowed_filesystem_roots()
    else:
        roots = [resolve_workspace_target(base_text)]

    terms = [term.lower() for term in extract_path_query_terms(query)]
    if not terms:
        return []

    hits: list[Path] = []
    for root in roots:
        if not root.exists() or not root.is_dir():
            continue
        if normalized_type in {"any", "dir"} and any(term in root.name.lower() for term in terms):
            hits.append(root)
            if len(hits) >= max_results:
                return hits
        for current_root, dir_names, file_names in os.walk(root):
            current = Path(current_root)
            try:
                depth = len(current.relative_to(root).parts)
            except ValueError:
                depth = 0
            if depth > max_depth:
                dir_names[:] = []
                continue

            if not include_hidden:
                dir_names[:] = [name for name in dir_names if not name.startswith(".")]
                file_names = [name for name in file_names if not name.startswith(".")]

            names_to_check: list[tuple[str, bool]] = []
            if normalized_type in {"any", "dir"}:
                names_to_check.extend((name, True) for name in dir_names)
            if normalized_type in {"any", "file"}:
                names_to_check.extend((name, False) for name in file_names)

            for name, is_dir in names_to_check:
                lowered_name = name.lower()
                if not any(term in lowered_name for term in terms):
                    continue
                target = current / name
                hits.append(target)
                if len(hits) >= max_results:
                    return hits

            if not recursive:
                dir_names[:] = []
    return hits


def guess_existing_target(raw_path: Any, *, expect_dir: bool | None = None) -> Path | None:
    text = str(raw_path or "").strip()
    if not text:
        return None

    for alias in known_folder_query_aliases(text):
        for candidate in known_folder_candidates(alias):
            if not candidate.exists():
                continue
            if expect_dir is True and not candidate.is_dir():
                continue
            if expect_dir is False and not candidate.is_file():
                continue
            if is_in_allowed_roots(candidate):
                return candidate

    try:
        direct = resolve_workspace_target(text)
        if direct.exists():
            if expect_dir is True and not direct.is_dir():
                return None
            if expect_dir is False and not direct.is_file():
                return None
            return direct
    except Exception:  # noqa: BLE001
        pass

    preferred_type = "any"
    if expect_dir is True:
        preferred_type = "dir"
    elif expect_dir is False:
        preferred_type = "file"

    hits = search_paths(
        query=text,
        base_path=".",
        recursive=True,
        include_hidden=False,
        max_results=8,
        path_type=preferred_type,
        max_depth=6,
    )
    if not hits:
        return None
    hits = sorted(hits, key=lambda item: len(item.parts))
    return hits[0]


def coerce_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "y", "on"}:
            return True
        if lowered in {"0", "false", "no", "n", "off"}:
            return False
    return default


def coerce_int(
    value: Any,
    default: int,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    try:
        if isinstance(value, str):
            parsed = int(value.strip())
        else:
            parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    if minimum is not None:
        parsed = max(minimum, parsed)
    if maximum is not None:
        parsed = min(maximum, parsed)
    return parsed
