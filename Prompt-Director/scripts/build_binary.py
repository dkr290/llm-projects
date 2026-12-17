from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import gradio


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a standalone Prompt Director binary with PyInstaller.")
    parser.add_argument(
        "--onefile",
        action="store_true",
        help="Bundle into a single executable (slower startup than the default --onedir bundle).",
    )
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parents[1]
    entry_script = project_root / "src" / "prompt_director" / "__init__.py"
    gradio_dir = Path(gradio.__file__).resolve().parent

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        "prompt-director",
        "--onefile" if args.onefile else "--onedir",
        "--add-data",
        f"{gradio_dir}{os.pathsep}gradio",
        "--collect-data",
        "gradio_client",
        "--collect-data",
        "safehttpx",
        "--collect-data",
        "groovy",
        "--collect-submodules",
        "langchain_openai",
        "--collect-submodules",
        "langchain_core",
        "--specpath",
        str(project_root / "build"),
        str(entry_script),
    ]

    print("Running:", " ".join(cmd))
    subprocess.run(cmd, cwd=project_root, check=True)

    exe_suffix = ".exe" if sys.platform == "win32" else ""
    if args.onefile:
        output_path = project_root / "dist" / f"prompt-director{exe_suffix}"
    else:
        output_path = project_root / "dist" / "prompt-director" / f"prompt-director{exe_suffix}"

    print(f"\nBuild complete: {output_path}")


if __name__ == "__main__":
    main()
