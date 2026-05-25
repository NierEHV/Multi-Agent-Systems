from __future__ import annotations

import re
from pathlib import Path
from typing import Any

INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "search": (
        "search", "find", "lookup", "news", "web", "google", "bing", "tavily",
        "搜索", "查找", "检索", "新闻", "网页", "最新",
    ),
    "rednote": (
        "rednote", "xiaohongshu", "xhs", "card", "cards", "carousel", "html",
        "小红书", "卡片", "图文", "封面", "排版", "生成图片",
    ),
    "filesystem": (
        "file", "files", "folder", "directory", "path",
        "desktop", "download", "downloads", "read file", "list files",
        "文件", "文件夹", "目录", "路径", "桌面", "下载", "读取文件", "列出文件",
    ),
}

ENV_IGNORE: set[str] = {
    "PATH", "HOME", "USER", "USERNAME", "PWD", "SHELL", "TERM",
    "TMP", "TEMP", "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE",
    "NODE_ENV", "PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV",
    "NPM_CONFIG_PREFIX", "CI",
}

EN_STOPWORDS: set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "into",
    "about", "what", "when", "where", "which", "please",
    "need", "want", "help", "make", "create", "generate",
}

ZH_STOPWORDS: set[str] = {
    "请问", "帮我", "一下", "这个", "那个", "怎么", "可以",
    "我要", "给我", "然后", "还有", "进行", "生成", "内容",
}


def compose_system_prompt(gateway: Any, agent: Any) -> str:
    skills = gateway._store.get_skills_by_ids(agent.skill_ids)
    builtins = [
        str(item).strip()
        for item in (getattr(agent, "builtin_capabilities", None) or [])
        if str(item).strip()
    ]

    sections = [agent.system_prompt]

    if builtins:
        sections.append(
            "Enabled built-in capabilities:\n"
            + "\n".join(f"- {capability}" for capability in builtins)
            + "\nUse built-in capabilities directly whenever they help inspect, read, or modify local files. "
              "Do not merely describe the steps if a suitable built-in capability is available."
        )

    if skills:
        skill_lines: list[str] = [
            "Available skills:",
            "Review the skill descriptions below before replying.",
            "If exactly one skill clearly matches the task, follow that skill's guidance.",
            "If multiple skills could apply, choose the most specific one.",
            "Do not assume every listed skill is relevant.",
            "",
            "<available_skills>",
        ]
        for skill in skills:
            location = str(skill.local_path or "").strip()
            if location:
                location = str((Path(location) / "SKILL.md").resolve())
            else:
                location = skill.id
            skill_lines.extend(
                [
                    "  <skill>",
                    f"    <name>{skill.name}</name>",
                    f"    <description>{skill.description}</description>",
                    f"    <location>{location}</location>",
                    "  </skill>",
                ]
            )
        skill_lines.append("</available_skills>")
        sections.append("\n".join(skill_lines))

    return "\n\n".join(section for section in sections if section)


def extract_query_tokens(text: str) -> set[str]:
    lowered = text.lower()
    tokens: set[str] = set()
    for token in re.findall(r"[a-z][a-z0-9_-]{2,}", lowered):
        if token in EN_STOPWORDS:
            continue
        tokens.add(token)
    for chunk in re.findall(r"[一-鿿]{2,6}", text):
        if chunk in ZH_STOPWORDS:
            continue
        tokens.add(chunk)
    return tokens


def looks_like_filesystem_intent(text: str) -> bool:
    lowered = text.lower()
    keyword_hits = (
        "file", "files", "folder", "directory", "dir", "path",
        "read", "write", "edit", "modify", "create", "delete", "remove",
        "rename", "move", "list", "code", "repo", "project",
        "目录", "文件", "读取", "查看", "写入", "修改",
        "创建", "删除", "重命名", "移动", "代码", "工程",
    )
    if any(keyword in lowered for keyword in keyword_hits):
        return True
    return bool(
        re.search(
            r"([a-zA-Z]:\\|[\\/][^\\/\s]+|\.{1,2}[\\/]|[a-zA-Z0-9_-]+\.(py|js|ts|tsx|json|md|yaml|yml|txt))",
            text,
        )
    )
