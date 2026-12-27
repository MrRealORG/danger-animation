#!/bin/sh
set -eu
cd "$(dirname "$0")"
blood build dangerclock --emit cdylib -o libdanger8.so
