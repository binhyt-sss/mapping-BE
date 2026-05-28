"""Main entry point for OCR UI (Streamlit)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def main():
    """Run the Streamlit UI application."""
    # Get the directory of this file
    ui_dir = Path(__file__).parent

    # Run streamlit with the app.py file
    app_file = ui_dir / "app.py"

    if not app_file.exists():
        print(f"Error: {app_file} not found!")
        sys.exit(1)

    print("Starting OCR UI application...")
    print(f"App file: {app_file}")
    print("URL: http://localhost:8501")
    print()

    # Run streamlit
    subprocess.run([
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_file),
        "--server.port=8501",
        "--server.address=0.0.0.0",
    ])


if __name__ == "__main__":
    main()
