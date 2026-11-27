MicroOS (MOS) 1.0 - boot partition quick reference
==================================================

Files you can create here from any computer (Windows, macOS, Linux):

  microos-wifi.txt   Wi-Fi network to join on next boot (see microos-wifi.txt.example)
  microos-recovery   (empty file) start in RECOVERY MODE on next boot
  microos-safe       (empty file) start in SAFE MODE for one boot
  ssh                (empty file) enable SSH maintenance access (user: mos, password: microos)

config.txt         display, power button and hardware options (see the MicroOS section)
cmdline.txt        kernel command line (one single line!)

Default login for SSH / Terminal: user "mos", password "microos" - change it in
Settings > Security.
