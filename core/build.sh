#!/usr/bin/env bash
# Builds the WebAssembly core. Needs the zig toolchain: python3 -m pip install ziglang
set -euo pipefail
cd "$(dirname "$0")"
out=../studio/src/assets/core.wasm
python3 -m ziglang c++ -target wasm32-freestanding -mcpu=generic+simd128+bulk_memory+nontrapping_fptoint+sign_ext \
  -std=c++20 -O3 -ffast-math -fno-exceptions -fno-rtti -fno-stack-protector -fno-sanitize=all -nostdlib \
  -Wl,--no-entry -Wl,--strip-all -Wl,-z,stack-size=1048576 -o "$out" danger.cpp
ls -la "$out" | awk '{print "core.wasm", $5, "bytes"}'
