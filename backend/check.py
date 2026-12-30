"""Run every check that must pass before a commit.

Usage, from the backend folder: python check.py
Ends with "ALL CHECKS PASSED" (exit code 0) or "CHECKS FAILED: ..." (exit code 1).
"""

import subprocess
import sys

CHECKS = {
    "Lint": ["-m", "ruff", "check", "."],
    "Format": ["-m", "ruff", "format", "--check", "."],
    "Django settings": ["manage.py", "check"],
    "Missing migrations": ["manage.py", "makemigrations", "--check", "--dry-run"],
    "Tests": ["-m", "pytest", "-q"],
}


def main() -> int:
    failed = []
    for name, arguments in CHECKS.items():
        print(f"\n== {name} ==", flush=True)
        # The commands are the fixed list above, never outside input.
        if subprocess.run([sys.executable, *arguments]).returncode != 0:  # noqa: S603
            failed.append(name)

    if failed:
        print(f"\nCHECKS FAILED: {', '.join(failed)}")
        return 1
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
