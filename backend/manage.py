#!/usr/bin/env python3
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path

# Auto-switch to virtualenv python if Django is not in current environment
try:
    import django
except ImportError:
    base_dir = Path(__file__).resolve().parent
    venv_py = base_dir / "venv" / "bin" / "python"
    if not venv_py.exists():
        venv_py = base_dir.parent / ".venv" / "bin" / "python"
    if venv_py.exists() and sys.executable != str(venv_py.resolve()):
        os.execv(str(venv_py), [str(venv_py)] + sys.argv)


def main():
    """Run administrative tasks."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()

