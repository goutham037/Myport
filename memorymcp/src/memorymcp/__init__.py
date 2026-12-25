"""MemoryMCP: local memory with receipts for coding agents.

Design rule that holds across every layer: the server and the CLI are the
source of truth; the agent is never trusted to report what it used or whether
a test passed. The server logs what it *returned* (recalled); the CLI's
``mm test`` records the real exit code.
"""

__version__ = "0.1.0"

DEFAULT_RECALL_BUDGET = 8000  # tokens returned by a single recall, at most
