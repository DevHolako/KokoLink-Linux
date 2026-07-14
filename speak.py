import sys
import socket

# Get text from stdin
text = sys.stdin.read().strip()
if not text:
    sys.exit(0)

import os

# Get voice from command line argument, default to bm_george
voice = sys.argv[1] if len(sys.argv) > 1 else "bm_george"

try:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    SOCKET_PATH = os.path.join(runtime_dir, "kokoro.socket")
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(SOCKET_PATH)
    client.sendall(f"{voice}:{text}".encode('utf-8'))
    client.close()
except Exception as e:
    print(f"Error connecting to Kokoro daemon socket: {e}", file=sys.stderr)
    sys.exit(1)
