#!/usr/bin/env bash
set -euo pipefail
dir=${1:-scripts/skyway_decks}
nice -n 15 c++ -std=c++17 -O3 -ffast-math -pthread scripts/skyway_decks/field.cpp -o "$dir"/field
time nice -n 15 "$dir"/field "$dir"/rays.in "$dir"/probes.raw 64
