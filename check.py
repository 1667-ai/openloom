"""Run the Open Loom export checker from a source checkout."""

from openloom_format.cli import main

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
