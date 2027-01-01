"""One exception to the check that keeps API keys out of public files. Importing this file turns it on.

The check blocks every "bearer ", because web requests send a key as "Bearer <key>". A news story of
31 December says "flag bearer", so exactly that phrase is let through. It is set here and not in
saved_run.py, which is part of the frozen code. See "The 31 December run stopped once" in docs/design.md.
"""
import re

from crossword import saved_run

saved_run.KEYS = re.compile(r"sk-ant-|api[_-]key|(?<!\bflag )bearer ", re.IGNORECASE)
