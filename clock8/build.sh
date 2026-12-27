#!/bin/sh
set -eu
cd "$(dirname "$0")"
BLOOD_CPU=${BLOOD_CPU:-generic} blood build dangerclock --release --emit cdylib -o libdanger8.so
