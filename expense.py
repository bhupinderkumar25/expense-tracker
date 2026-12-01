"""Entry point:  python expense.py <command>   (run without arguments for help)"""
import sys

from tracker.cli import main

if __name__ == "__main__":
    sys.exit(main())
