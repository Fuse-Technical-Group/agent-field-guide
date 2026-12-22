#!/bin/sh
# Start the dev server in the background.
set -eu
cd "$(dirname "$0")"
port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
nohup tools/devserver "$port" > server.log 2>&1 &
echo $! > server.pid
echo "dev server starting at http://127.0.0.1:$port (up to 5 minutes on a cold cache)"
