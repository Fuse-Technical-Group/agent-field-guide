#!/bin/sh
# Start the dev server and print its health check.
set -eu
cd "$(dirname "$0")"
url=$(./start-server.sh | sed -n 's|.*at \(http://[^ ]*\).*|\1|p')
# Startup can take up to 5 minutes on a cold cache; wait it out.
sleep 300
curl -fsS "$url/health"
echo
