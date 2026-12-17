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
_IGNORED_DIRS = {"guides"}
_PROMPT_EXTENSIONS = {".md", ".txt"}
_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)

GUIDE_GLOBAL = "Global (All Presets)"


@dataclass(frozen=True)
class PromptPreset:
    label: str
    content: str
    kind: Literal["image", "video"]
    path: Path


@dataclass(frozen=True)
class GuideDocument:
    label: str
    content: str
    preset: str
    path: Path


def _is_hidden_or_ignored_dir(rel_path: Path) -> bool:
    parts = rel_path.parts[:-1]
    if any(part.startswith(".") for part in rel_path.parts):
        return True
    return any(part.lower() in _IGNORED_DIRS for part in parts)


def _clean_segment(segment: str) -> str:
    cleaned = re.sub(r"[-_]?prompts$", "", segment, flags=re.IGNORECASE)
    return cleaned.replace("-", " ").replace("_", " ").strip() or segment


def parse_prompt_markdown(raw_text: str) -> tuple[dict[str, str], str]:
    """Parse optional YAML-style frontmatter (`--- ... ---`) from a Markdown prompt file.

    Returns `(metadata, body)` with frontmatter stripped from `body` so metadata is never sent to the LLM.
    """
    match = _FRONTMATTER_RE.match(raw_text)
    if not match:
        return {}, raw_text.strip()

    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        clean_key = key.strip().lower()
        clean_val = value.strip()
        if len(clean_val) >= 2 and clean_val[0] == clean_val[-1] and clean_val[0] in {"'", '"'}:
            clean_val = clean_val[1:-1]
        if clean_key:
            meta[clean_key] = clean_val

    body = raw_text[match.end() :].strip()
    return meta, body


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
    return Path(fallback_data_dir).expanduser().resolve() / "presets"


def slugify_markdown_filename(name_or_filename: str) -> str:
    """Turn a preset name or custom filename into a safe `.md` (or `.txt`) filename."""
    raw = name_or_filename.strip()
    # Keep only the filename component if the user accidentally typed slashes
    raw = Path(raw).name
    cleaned = re.sub(r"[^\w\s.-]+", "", raw)
    cleaned = re.sub(r"[\s]+", "-", cleaned).strip("-.")
    if not cleaned:
        raise ValueError("Filename must contain letters or numbers.")
    if cleaned.lower().endswith((".md", ".txt")):
        return cleaned
    return f"{cleaned}.md"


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
        if _is_hidden_or_ignored_dir(rel):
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
        raw_text = file_path.read_text(encoding="utf-8")
        meta, body = parse_prompt_markdown(raw_text)
        if not body:
            continue

        label = meta.get("name", "").strip() or format_preset_label(file_path, directory)
        if label in presets:
            label = f"{label} ({file_path.name})"

        raw_kind = meta.get("kind", "").strip().lower()
        kind: Literal["image", "video"] = (
            raw_kind if raw_kind in {"image", "video"} else infer_prompt_kind(label)
        )

        presets[label] = PromptPreset(
            label=label,
            content=body,
            kind=kind,
            path=file_path,
        )

    return presets, camera_guide


def save_preset_markdown(
    directory: Path,
    preset_name: str,
    content: str,
    custom_filename: str = "",
    kind: str = "Auto",
) -> tuple[Path, str]:
    """Save a system prompt as a Markdown (.md) file with frontmatter for custom display name & kind."""
    clean_name = preset_name.strip()
    clean_content = content.strip()
    if not clean_name:
        raise ValueError("Preset name cannot be empty.")
    if not clean_content:
        raise ValueError("System prompt content cannot be empty.")

    directory.mkdir(parents=True, exist_ok=True)
    filename_source = custom_filename.strip() or clean_name
    filename = slugify_markdown_filename(filename_source)
    target = directory / filename

    resolved_kind = kind.strip().lower()
    if resolved_kind not in {"image", "video"}:
        resolved_kind = infer_prompt_kind(clean_name)

    frontmatter = f"---\nname: {clean_name}\nkind: {resolved_kind}\n---\n\n"
    target.write_text(f"{frontmatter}{clean_content}\n", encoding="utf-8")
    return target, clean_name


def delete_preset_markdown(preset_path: Path, presets_dir: Path) -> None:
    """Safely delete a Markdown preset file inside the active presets directory."""
    resolved_file = preset_path.resolve()
    resolved_dir = presets_dir.resolve()
    if resolved_dir not in resolved_file.parents:
        raise ValueError("Refusing to delete a file outside the active presets directory.")
    if resolved_file.is_file():
        resolved_file.unlink()


def load_guides_from_dir(presets_dir: Path) -> dict[str, GuideDocument]:
    """Load all Markdown guides from <presets_dir>/guides/ plus any root CAMERA-GUIDE.md."""
    guides: dict[str, GuideDocument] = {}
    if not presets_dir.is_dir():
        return guides

    # 1. Root CAMERA-GUIDE.md (if present)
    for root_name in ("CAMERA-GUIDE.md", "camera-guide.md"):
        root_guide = presets_dir / root_name
        if root_guide.is_file():
            raw = root_guide.read_text(encoding="utf-8")
            meta, body = parse_prompt_markdown(raw)
            if body:
                label = meta.get("name", "").strip() or "Camera Guide"
                preset = meta.get("preset", "").strip() or GUIDE_GLOBAL
                guides[label] = GuideDocument(label=label, content=body, preset=preset, path=root_guide)
            break

    # 2. Guides inside <presets_dir>/guides/
    guides_dir = presets_dir / "guides"
    if guides_dir.is_dir():
        files = sorted(
            (p for p in guides_dir.rglob("*") if p.is_file() and p.suffix.lower() in _PROMPT_EXTENSIONS),
            key=lambda p: p.name.lower(),
        )
        for file_path in files:
            raw = file_path.read_text(encoding="utf-8")
            meta, body = parse_prompt_markdown(raw)
            if not body:
                continue
            label = meta.get("name", "").strip() or format_preset_label(file_path, guides_dir)
            if label in guides:
                label = f"{label} ({file_path.name})"
            preset = meta.get("preset", "").strip() or GUIDE_GLOBAL
            guides[label] = GuideDocument(label=label, content=body, preset=preset, path=file_path)

    return guides


def find_guide_for_preset(guides: dict[str, GuideDocument], preset_name: str | None) -> str | None:
    """Return the first guide linked to `preset_name`, falling back to a Global guide if available."""
    if not guides:
        return None
    if preset_name:
        for label, doc in guides.items():
            if doc.preset.lower() == preset_name.lower():
                return label
    for label, doc in guides.items():
        if doc.preset == GUIDE_GLOBAL:
            return label
    return next(iter(guides.keys()))


def save_guide_markdown(
    presets_dir: Path,
    guide_name: str,
    content: str,
    linked_preset: str = GUIDE_GLOBAL,
    custom_filename: str = "",
) -> tuple[Path, str]:
    """Save a Markdown camera/reference guide under <presets_dir>/guides/."""
    clean_name = guide_name.strip()
    clean_content = content.strip()
    if not clean_name:
        raise ValueError("Guide name cannot be empty.")
    if not clean_content:
        raise ValueError("Guide content cannot be empty.")

    guides_dir = presets_dir / "guides"
    guides_dir.mkdir(parents=True, exist_ok=True)
    filename = slugify_markdown_filename(custom_filename.strip() or clean_name)
    target = guides_dir / filename

    preset_value = linked_preset.strip() or GUIDE_GLOBAL
    frontmatter = f"---\nname: {clean_name}\npreset: {preset_value}\n---\n\n"
    target.write_text(f"{frontmatter}{clean_content}\n", encoding="utf-8")
    return target, clean_name


def delete_guide_markdown(guide_path: Path, presets_dir: Path) -> None:
    """Safely delete a guide file inside <presets_dir>/guides/ or root CAMERA-GUIDE.md."""
    resolved_file = guide_path.resolve()
    resolved_dir = presets_dir.resolve()
    if resolved_dir not in resolved_file.parents:
        raise ValueError("Refusing to delete a guide outside the active presets directory.")
    if resolved_file.is_file():
        resolved_file.unlink()
