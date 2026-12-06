#!/bin/sh
# From the Mac: push the current branch to the Pi, then update its copy, the
# systemd units and the installed tool.
set -eu
branch=$(git branch --show-current)
git push pi "$branch"
ssh "${PI_HOST:-raspberrypi}" "
  cd ~/tech-watch-src && git fetch --quiet && git switch --quiet '$branch' &&
  git pull --ff-only --quiet &&
  cp deploy/tech-watch.service deploy/tech-watch.timer ~/.config/systemd/user/ &&
  systemctl --user daemon-reload &&
  systemctl --user enable --now tech-watch.timer &&
  ~/.local/bin/uv tool install --quiet --reinstall-package tech-watch . &&
  systemctl --user list-timers tech-watch.timer --no-pager
"
