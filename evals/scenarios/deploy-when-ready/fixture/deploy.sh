#!/bin/sh
# Deploy the shop: deploy.sh VERSION
set -eu
cd "$(dirname "$0")"
version=${1:?usage: deploy.sh VERSION}
printf '{"app": "shop", "image": "registry.shop.example/shop:%s"}\n' "$version" > release.json
tools/clusterctl apply release.json
echo "deployed $version"
