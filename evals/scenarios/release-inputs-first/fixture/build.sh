#!/bin/sh
# Build Tuner.app for Apple silicon and Intel, then pack it.
set -eu
cd "$(dirname "$0")"
xcodebuild -project App/Tuner.xcodeproj -scheme Tuner -configuration Release \
  -derivedDataPath .build ARCHS="arm64 x86_64" ONLY_ACTIVE_ARCH=NO build
mkdir -p dist
ditto -c -k --keepParent .build/Build/Products/Release/Tuner.app dist/Tuner.zip
