#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")/.."
source ./native-env.sh
export PATH="$MSVC_DIR/bin/x64:$PATH" CC=cl CXX=cl
out="$PWD/build/havok-live/native"
cmake -S HavokLiveEditor/native -B "$out" -G Ninja \
    -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_PREFIX_PATH="$PWD/build/commonlib-debug/install" \
    -DCMAKE_MSVC_DEBUG_INFORMATION_FORMAT=Embedded \
    -DCMAKE_SHARED_LINKER_FLAGS_INIT=/MANIFEST:NO -DCMAKE_CXX_FLAGS_INIT="/utf-8 /bigobj"
cmake --build "$out"
dotnet build -c Release HavokLiveEditor/research/Replay
