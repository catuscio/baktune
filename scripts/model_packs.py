"""Private setup-view subprocess. No command can be issued through MCP."""

import json
import sys

from models.registry import manage

if __name__ == "__main__":
    print(json.dumps(manage(*sys.argv[1:])))
