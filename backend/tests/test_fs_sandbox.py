from __future__ import annotations

import os
from pathlib import Path

from app.core.fs_sandbox import (
    coerce_bool,
    coerce_int,
    desktop_candidates,
    extract_path_query_terms,
    known_folder_candidates,
    known_folder_query_aliases,
    resolve_root_label_target,
    resolve_special_path_alias,
    root_label_aliases,
    workspace_root,
)


# --- coerce_bool ----------------------------------------------------------

def test_coerce_bool_true_values():
    assert coerce_bool(True) is True
    assert coerce_bool(1) is True
    assert coerce_bool("1") is True
    assert coerce_bool("true") is True
    assert coerce_bool("yes") is True
    assert coerce_bool("on") is True


def test_coerce_bool_false_values():
    assert coerce_bool(False) is False
    assert coerce_bool(0) is False
    assert coerce_bool("0") is False
    assert coerce_bool("false") is False
    assert coerce_bool("no") is False
    assert coerce_bool("off") is False
    assert coerce_bool("") is False


def test_coerce_bool_default():
    assert coerce_bool(None, default=True) is True
    assert coerce_bool(None, default=False) is False
    assert coerce_bool([], default=True) is True


# --- coerce_int -----------------------------------------------------------

def test_coerce_int_valid():
    assert coerce_int("42", 0) == 42
    assert coerce_int(42, 0) == 42
    assert coerce_int("-10", 5) == -10


def test_coerce_int_invalid():
    assert coerce_int("abc", 0) == 0
    assert coerce_int(None, 99) == 99
    assert coerce_int([], 77) == 77
    assert coerce_int("", 0) == 0


# --- workspace_root -------------------------------------------------------

def test_workspace_root_returns_path():
    root = workspace_root()
    assert isinstance(root, Path)
    assert root.is_absolute()


# --- desktop_candidates ---------------------------------------------------

def test_desktop_candidates_returns_list():
    candidates = desktop_candidates()
    assert isinstance(candidates, list)
    assert len(candidates) >= 1
    assert all(isinstance(c, Path) for c in candidates)


def test_desktop_candidates_includes_home_desktop():
    home_desktop = Path.home() / "Desktop"
    candidates = desktop_candidates()
    resolved = set()
    for c in candidates:
        try:
            resolved.add(str(c.resolve()))
        except OSError:
            resolved.add(str(c))
    assert str(home_desktop.resolve()) in resolved


# --- known_folder_candidates ----------------------------------------------

def test_known_folder_candidates_desktop():
    candidates = known_folder_candidates("desktop")
    assert len(candidates) >= 1


def test_known_folder_candidates_unknown():
    assert known_folder_candidates("nonexistent_folder") == []


def test_known_folder_candidates_downloads():
    candidates = known_folder_candidates("downloads")
    assert any("Downloads" in str(c) for c in candidates)


# --- resolve_special_path_alias -------------------------------------------

def test_resolve_special_path_alias_empty():
    assert resolve_special_path_alias("") is None
    assert resolve_special_path_alias("   ") is None


def test_resolve_special_path_alias_desktop():
    result = resolve_special_path_alias("desktop")
    if Path.home() / "Desktop" and (Path.home() / "Desktop").exists():
        assert result is not None
    # If Desktop doesn't exist, it may still return a candidate


def test_resolve_special_path_alias_unknown():
    assert resolve_special_path_alias("zzz_not_a_special_path_xyz") is None


# --- root_label_aliases ---------------------------------------------------

def test_root_label_aliases_returns_set():
    root = Path.home()
    aliases = root_label_aliases(root)
    assert isinstance(aliases, set)


def test_root_label_aliases_includes_basename():
    root = Path.home() / "test-folder"
    aliases = root_label_aliases(root)
    assert "test-folder" in aliases


# --- resolve_root_label_target --------------------------------------------

def test_resolve_root_label_target_empty():
    assert resolve_root_label_target("") is None


def test_resolve_root_label_target_non_existent():
    assert resolve_root_label_target("xyz_not_a_folder_123") is None


# --- known_folder_query_aliases -------------------------------------------

def test_known_folder_query_aliases_desktop():
    result = known_folder_query_aliases("search desktop files")
    assert "desktop" in result


def test_known_folder_query_aliases_downloads():
    result = known_folder_query_aliases("find 下载")
    assert "downloads" in result


def test_known_folder_query_aliases_multiple():
    result = known_folder_query_aliases("check desktop and documents")
    assert "desktop" in result
    assert "documents" in result


def test_known_folder_query_aliases_empty():
    result = known_folder_query_aliases("random unrelated text")
    assert result == []


# --- extract_path_query_terms ---------------------------------------------

def test_extract_path_query_terms_basic():
    result = extract_path_query_terms("desktop")
    assert "desktop" in [t.lower() for t in result]


def test_extract_path_query_terms_dedup():
    result = extract_path_query_terms("desktop desktop desktop")
    # All entries should be unique
    lowered = [t.lower() for t in result]
    assert lowered.count("desktop") == 1
