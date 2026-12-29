#!/usr/bin/env bash
# Temporarily slow down one part of an AMD card on Linux (amdgpu driver), to find out which part fails.
# Every setting here is gone after a reboot.
#
#   sudo bash linux_clocks.sh status        show the current state
#   sudo bash linux_clocks.sh normal        driver default
#   sudo bash linux_clocks.sh low           everything at the lowest clocks
#   sudo bash linux_clocks.sh core-slow     core at its lowest clock, memory normal
#   sudo bash linux_clocks.sh memory-slow   memory at its lowest clock, core normal
#
# More than one AMD card? Choose it:  sudo CARD=card1 bash linux_clocks.sh status
set -euo pipefail

ROOT="${SYSFS_DRM:-/sys/class/drm}"
if [ -n "${CARD:-}" ]; then
  P="$ROOT/$CARD/device"
else
  P=""
  for f in "$ROOT"/card*/device/pp_dpm_mclk; do
    if [ -e "$f" ]; then P="$(dirname "$f")"; break; fi
  done
fi
if [ -z "$P" ] || [ ! -e "$P/power_dpm_force_performance_level" ]; then
  echo "No AMD card with clock control found." >&2; exit 1
fi
LEVEL="$P/power_dpm_force_performance_level"

status() {
  echo "card:   $P"
  echo "level:  $(cat "$LEVEL")"
  echo "core:";   sed 's/^/  /' "$P/pp_dpm_sclk"
  echo "memory:"; sed 's/^/  /' "$P/pp_dpm_mclk"
}

case "${1:-status}" in
  status)      ;;
  normal)      echo auto > "$LEVEL" ;;
  low)         echo low  > "$LEVEL" ;;
  core-slow)   echo auto > "$LEVEL"; echo manual > "$LEVEL"; echo 0 > "$P/pp_dpm_sclk" ;;
  memory-slow) echo auto > "$LEVEL"; echo manual > "$LEVEL"; echo 0 > "$P/pp_dpm_mclk" ;;
  *)           sed -n '2,12p' "$0"; exit 2 ;;
esac
status
