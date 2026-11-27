# Shown on SSH / terminal login
if [ -n "$SSH_CONNECTION" ] && [ -z "$MOS_MOTD_SHOWN" ]; then
  export MOS_MOTD_SHOWN=1
  echo "MicroOS maintenance shell. Recovery menu: sudo /usr/lib/microos/bin/mos-recovery-tui"
fi
