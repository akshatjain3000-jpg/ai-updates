from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import PUBLIC_DIR, ROOT, load_env

SITE_DIR = PUBLIC_DIR


def site_files() -> list[Path]:
    files: list[Path] = []
    for path in SITE_DIR.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(SITE_DIR)
        if ".git" in rel.parts:
            continue
        if path.name.endswith("-email.html"):
            continue
        files.append(path)
    return files


def run_git(*args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "-C", str(SITE_DIR), *args],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def _copy_site_to_pages_root() -> None:
    """GitHub Pages for this project serves the repository root, not public/."""
    for path in site_files():
        rel = path.relative_to(SITE_DIR)
        dest = ROOT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(path.read_bytes())
    nojekyll = ROOT / ".nojekyll"
    if not nojekyll.exists():
        nojekyll.write_text("", encoding="utf-8")


def _publish_from_actions(base: str) -> str:
    if not (ROOT / ".git").exists():
        raise SystemExit("GitHub Actions checkout is not a git repo.")
    _copy_site_to_pages_root()
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"

    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(ROOT), *args],
            check=False,
            capture_output=True,
            text=True,
            env=env,
        )

    for rel in (".nojekyll", "index.html", "audio", "data"):
        if (ROOT / rel).exists():
            git("add", "--", rel)
    for path in ROOT.glob("????-??-??.html"):
        git("add", "--", path.name)
    status = git("status", "--porcelain")
    if status.stdout.strip():
        commit = git(
            "-c",
            "user.name=github-actions[bot]",
            "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit",
            "-m",
            "Update the public AI updates page.",
        )
        if commit.returncode != 0:
            raise SystemExit(commit.stderr or commit.stdout)
        push = git("push", "origin", "HEAD:main")
        if push.returncode != 0:
            pulled = git("pull", "--rebase", "origin", "main")
            if pulled.returncode != 0:
                raise SystemExit(
                    "Could not publish the updates page to GitHub Pages.\n"
                    + (pulled.stderr or pulled.stdout)
                    + "\n"
                    + (push.stderr or push.stdout)
                )
            push = git("push", "origin", "HEAD:main")
        if push.returncode != 0:
            raise SystemExit(
                "Could not publish the updates page to GitHub Pages.\n"
                + (push.stderr or push.stdout)
            )
    print(base or "Published public updates page")
    return base


def publish() -> str:
    env = load_env()
    base = (env.get("PUBLIC_BASE_URL") or "").rstrip("/")
    if os.environ.get("GITHUB_ACTIONS") == "true" and not (SITE_DIR / ".git").exists():
        return _publish_from_actions(base)
    if not (SITE_DIR / ".git").exists():
        raise SystemExit("public/ is not a git repo. Create the GitHub Pages repo first.")

    rels = [path.relative_to(SITE_DIR).as_posix() for path in site_files()]
    if rels:
        run_git("add", "--", *rels)
    status = run_git("status", "--porcelain")
    if status.stdout.strip():
        commit = run_git(
            "-c",
            "user.name=Akshat Jain",
            "-c",
            "user.email=akshatjain3000@gmail.com",
            "commit",
            "-m",
            "Update the public AI updates page.",
        )
        if commit.returncode != 0:
            raise SystemExit(commit.stderr or commit.stdout)

    push = run_git("push", "origin", "HEAD:main")
    if push.returncode != 0:
        raise SystemExit(
            "Could not publish the updates page to GitHub Pages.\n"
            + (push.stderr or push.stdout)
        )
    print(base or "Published public updates page")
    return base


def main() -> None:
    publish()


if __name__ == "__main__":
    main()
