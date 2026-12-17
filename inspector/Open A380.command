#!/bin/zsh
# Launch one Blender session with the aircraft sidebar.
set -eu
root="${0:A:h}"
file="$root/A380.blend"
if [[ ! -r "$file" && -r "$root/A380-Complete.blend" ]]; then file="$root/A380-Complete.blend"; fi
panel="$root/Tools/A380_Inspector.py"
if [[ ! -r "$file" || ! -r "$panel" ]]; then
    print -u2 "Keep A380.blend, Tools and this launcher together."
    exit 1
fi
bins=("${BLENDER:-}" "/Applications/Blender.app/Contents/MacOS/Blender" "$HOME/Applications/Blender.app/Contents/MacOS/Blender" /Applications/Blender*.app/Contents/MacOS/Blender(N) "${commands[blender]:-}")
for bin in "${bins[@]}"; do
    if [[ -f "$bin" && -x "$bin" ]]; then
        exec "$bin" "$file" --python "$panel"
    fi
done
print -u2 "Open A380.blend in Blender 5.2 or newer. The sidebar is optional."
exit 1
