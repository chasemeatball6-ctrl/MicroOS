"""MicroOS version history (Part 23). Newest first."""

HISTORY = [
    ("1.0.2", "2026-11-29", "MOS 1.0.2 - ribbon camera support",
     ["Camera and QR Scanner work with Raspberry Pi ribbon (CSI) cameras through rpicam/libcamera",
      "Ribbon camera photos at full sensor resolution; video recording; mirror and rotation"]),
    ("1.0.1", "2026-11-29", "MOS 1.0.1 - faster on big screens",
     ["Frames are written straight into screen memory (one copy instead of four)",
      "Mouse moves over still content repaint only the pointer (smooth at 1920x1080)",
      "No per-frame dimming work on HDMI monitors at normal brightness; translucent shapes are cached",
      "Music player with keyboard and mouse control; Screen Cast app removed"]),
    ("1.0.0", "2026-11-27", "MOS 1.0 - first release",
     ["Bootable Raspberry Pi Zero 2 W image based on Raspberry Pi OS Lite (Trixie, 32-bit)",
      "Adaptive Android-inspired shell: home pages, dock, folders, widgets, drawer, shade, recents",
      "Framebuffer display engine with 0/90/180/270 rotation and aligned touch + mouse input",
      "30 built-in apps including USB camera, files, settings, update center and recovery",
      "First-boot wizard, lock screen PIN, notifications, power menu, GPIO power button support",
      "Signed app-layer updates with automatic rollback, crash-restart supervisor and recovery mode"]),
]
