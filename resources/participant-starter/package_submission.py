"""Package the strategy as a ZIP containing one Python file."""
from pathlib import Path
import zipfile

STRATEGY_FILENAME = "examplealgo.py"


def build_submission(root: Path) -> Path:
    root = root.resolve()
    strategy = root / STRATEGY_FILENAME
    if not strategy.is_file():
        raise ValueError(f"Missing strategy file: {STRATEGY_FILENAME}")
    if strategy.is_symlink() or not strategy.resolve().is_relative_to(root):
        raise ValueError(f"Strategy must be a regular file inside the strategy folder: {strategy}")

    target = root / "submission.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(strategy, strategy.name)
    print(f"Created {target.name} ({target.stat().st_size:,} bytes):")
    print(f"  {strategy.name}")
    print("Email the ZIP to tsls95@durham.ac.uk and include your team name in the email.")
    return target


if __name__ == "__main__":
    try:
        build_submission(Path(__file__).resolve().parent)
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc))
