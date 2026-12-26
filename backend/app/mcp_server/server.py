# This is done to avoid circular import problem.

from app.mcp_server.instance import mcp

# Importing this package registers all tools.
from app.mcp_server import tools
