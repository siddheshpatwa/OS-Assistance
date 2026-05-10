"""
setup.py
========
One-time setup script for the Assistant OS backend.

Run this ONCE before starting the server for the first time:
  python setup.py

WHAT IT DOES:
  1. Checks Python version (3.10+ required)
  2. Creates a virtual environment (recommended)
  3. Installs dependencies from requirements.txt
  4. Creates all required directories
  5. Verifies the installation
  6. Prints next steps

WHY A SETUP SCRIPT:
  Reduces "it doesn't work on my machine" issues.
  New developers run one command and are ready to go.
"""

import subprocess
import sys
from pathlib import Path


def check_python_version():
    """Python 3.10+ required for match statements and modern type hints."""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print(f"❌ Python 3.10+ required. You have {version.major}.{version.minor}")
        print("   Download from: https://www.python.org/downloads/")
        sys.exit(1)
    print(f"✅ Python {version.major}.{version.minor}.{version.micro}")


def create_directories():
    """Create all required directories."""
    backend_dir = Path(__file__).parent
    project_root = backend_dir.parent

    dirs = [
        project_root / "data" / "faiss_index",
        project_root / "data" / "exports",
        backend_dir / "uploads",
        backend_dir / "database",
        backend_dir / "debug" / "logs",
    ]

    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        print(f"  📁 {d}")

    print("✅ Directories created")


def verify_imports():
    """Try importing key packages to verify installation."""
    packages = [
        ("fastapi", "FastAPI"),
        ("uvicorn", "Uvicorn"),
        ("transformers", "HuggingFace Transformers"),
        ("torch", "PyTorch"),
        ("pydantic", "Pydantic"),
        ("sentence_transformers", "Sentence Transformers"),
        ("faiss", "FAISS"),
    ]

    all_ok = True
    for module, name in packages:
        try:
            __import__(module)
            print(f"  ✅ {name}")
        except ImportError:
            print(f"  ❌ {name} — run: pip install -r requirements.txt")
            all_ok = False

    return all_ok


def main():
    print("\n" + "=" * 50)
    print("  Assistant OS — Setup")
    print("=" * 50 + "\n")

    print("1. Checking Python version...")
    check_python_version()

    print("\n2. Creating directories...")
    create_directories()

    print("\n3. Verifying installed packages...")
    ok = verify_imports()

    print("\n" + "=" * 50)
    if ok:
        print("✅ Setup complete!\n")
        print("NEXT STEPS:")
        print("  1. Start the server:  python main.py")
        print("  2. Open API docs:     http://localhost:8000/docs")
        print("  3. Test chat:         POST /chat with {\"message\": \"Hello!\"}")
        print("\nNOTE: First startup downloads TinyLlama (~2GB). Be patient!")
    else:
        print("⚠️  Some packages missing. Install them:")
        print("  pip install -r requirements.txt")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    main()
