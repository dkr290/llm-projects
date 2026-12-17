from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

MODE_AUTO = "Auto"
TASK_MODES: list[str] = [
    MODE_AUTO,
    "I2I",
    "T2I",
    "I2V",
    "T2V",
    "Retake",
    "Ref2VA",
]

_IGNORED_FILENAMES = {"readme.md", "camera-guide.md", "license", "license.md", "license.txt"}
_PROMPT_EXTENSIONS = {".md", ".txt"}


@dataclass(frozen=True)
class PromptPreset:
    label: str
    content: str
    kind: Literal["image", "video"]
    path: Path


def _is_hidden(rel_path: Path) -> bool:
    return any(part.startswith(".") for part in rel_path.parts)


def _clean_segment(segment: str) -> str:
    cleaned = re.sub(r"[-_]?prompts$", "", segment, flags=re.IGNORECASE)
    return cleaned.replace("-", " ").replace("_", " ").strip() or segment


def format_preset_label(file_path: Path, root_dir: Path | None = None) -> str:
    """Create a readable preset label from a file path (supports flat or nested directories)."""
    if root_dir is None:
        return _clean_segment(file_path.stem)

    rel = file_path.relative_to(root_dir)
    if len(rel.parts) == 1:
        return _clean_segment(file_path.stem)

    folder_parts = [_clean_segment(part) for part in rel.parts[:-1]]
    folder_label = " / ".join(folder_parts)
    stem = file_path.stem
    suffix = re.sub(r"^SYSTEM_PROMPT[\s_-]*", "", stem, flags=re.IGNORECASE).strip()
    if suffix:
        return f"{folder_label} — {suffix}"
    return folder_label


def infer_prompt_kind(label: str) -> Literal["image", "video"]:
    lowered = label.lower()
    if any(token in lowered for token in ("ltx", "minimax", "pika", "wan", "kling", "video", "i2v", "t2v")):
        return "video"
    return "image"


def resolve_effective_mode(selected_mode: str, kind: Literal["image", "video"], has_images: bool) -> str:
    """Resolve 'Auto' into I2V/T2V (for video presets) or I2I/T2I (for image presets)."""
    if selected_mode != MODE_AUTO:
        return selected_mode
    if kind == "video":
        return "I2V" if has_images else "T2V"
    return "I2I" if has_images else "T2I"


def resolve_presets_dir(configured_dir: str, fallback_data_dir: str | Path) -> Path:
    """Return the active Markdown presets directory (explicit path, or <data_dir>/presets)."""
    if configured_dir.strip():
        return Path(configured_dir.strip()).expanduser().resolve()
    return (Path(fallback_data_dir).expanduser().resolve() / "presets")


def load_prompts_from_dir(directory: Path) -> tuple[dict[str, PromptPreset], str]:
    """Recursively load all .md/.txt prompt files and optional CAMERA-GUIDE.md from any directory."""
    if not directory.is_dir():
        return {}, ""

    camera_guide = ""
    discovered: list[Path] = []
    for candidate in directory.rglob("*"):
        if not candidate.is_file():
            continue
        rel = candidate.relative_to(directory)
        if _is_hidden(rel):
            continue
        lower_name = candidate.name.lower()
        if lower_name == "camera-guide.md" and not camera_guide:
            camera_guide = candidate.read_text(encoding="utf-8")
            continue
        if lower_name in _IGNORED_FILENAMES:
            continue
        if candidate.suffix.lower() not in _PROMPT_EXTENSIONS:
            continue
        discovered.append(candidate)

    discovered.sort(key=lambda p: str(p.relative_to(directory)).lower())

    presets: dict[str, PromptPreset] = {}
    for file_path in discovered:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            continue
        label = format_preset_label(file_path, directory)
        if label in presets:
            label = f"{label} ({file_path.name})"
        presets[label] = PromptPreset(
            label=label,
            content=content,
            kind=infer_prompt_kind(label),
            path=file_path,
        )

    return presets, camera_guide


def _slugify_filename(preset_name: str) -> str:
    cleaned = re.sub(r"[^\w\s.-]+", "", preset_name.strip())
    cleaned = re.sub(r"[\s]+", "-", cleaned).strip("-.")
    if not cleaned:
        raise ValueError("Preset name must contain letters or numbers.")
    if cleaned.lower().endswith((".md", ".txt")):
        return cleaned
    return f"{cleaned}.md"


def save_preset_markdown(directory: Path, preset_name: str, content: str) -> Path:
    """Save a system prompt as a Markdown (.md) file inside the active presets directory."""
    clean_content = content.strip()
    if not clean_content:
        raise ValueError("System prompt content cannot be empty.")

    directory.mkdir(parents=True, exist_ok=True)
    filename = _slugify_filename(preset_name)
    target = directory / filename
    target.write_text(f"{clean_content}\n", encoding="utf-8")
    return target
