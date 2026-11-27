"""US keyboard map for evdev key codes -> (key name, char, shifted char)."""

# evdev code: (name, normal, shifted)
KEYS = {
    1: ("esc", "", ""), 14: ("backspace", "", ""), 15: ("tab", "\t", "\t"), 28: ("enter", "\n", "\n"),
    96: ("enter", "\n", "\n"), 57: ("space", " ", " "), 111: ("delete", "", ""),
    102: ("home", "", ""), 107: ("end", "", ""), 104: ("pageup", "", ""), 109: ("pagedown", "", ""),
    103: ("up", "", ""), 108: ("down", "", ""), 105: ("left", "", ""), 106: ("right", "", ""),
    125: ("super", "", ""), 126: ("super", "", ""), 127: ("menu", "", ""), 139: ("menu", "", ""),
    158: ("back", "", ""), 172: ("homepage", "", ""), 116: ("power", "", ""), 142: ("sleep", "", ""),
    113: ("mute", "", ""), 114: ("volumedown", "", ""), 115: ("volumeup", "", ""),
    164: ("playpause", "", ""), 163: ("nextsong", "", ""), 165: ("previoussong", "", ""), 166: ("stopcd", "", ""),
    200: ("play", "", ""), 201: ("pause", "", ""),
    224: ("brightnessdown", "", ""), 225: ("brightnessup", "", ""), 99: ("print", "", ""),
    2: ("1", "1", "!"), 3: ("2", "2", "@"), 4: ("3", "3", "#"), 5: ("4", "4", "$"), 6: ("5", "5", "%"),
    7: ("6", "6", "^"), 8: ("7", "7", "&"), 9: ("8", "8", "*"), 10: ("9", "9", "("), 11: ("0", "0", ")"),
    12: ("minus", "-", "_"), 13: ("equal", "=", "+"), 26: ("lbracket", "[", "{"), 27: ("rbracket", "]", "}"),
    39: ("semicolon", ";", ":"), 40: ("quote", "'", '"'), 41: ("grave", "`", "~"), 43: ("backslash", "\\", "|"),
    51: ("comma", ",", "<"), 52: ("dot", ".", ">"), 53: ("slash", "/", "?"),
    55: ("kpasterisk", "*", "*"), 74: ("kpminus", "-", "-"), 78: ("kpplus", "+", "+"), 98: ("kpslash", "/", "/"),
    83: ("kpdot", ".", "."), 71: ("kp7", "7", "7"), 72: ("kp8", "8", "8"), 73: ("kp9", "9", "9"),
    75: ("kp4", "4", "4"), 76: ("kp5", "5", "5"), 77: ("kp6", "6", "6"), 79: ("kp1", "1", "1"),
    80: ("kp2", "2", "2"), 81: ("kp3", "3", "3"), 82: ("kp0", "0", "0"),
}
for i, code in enumerate(range(59, 69)):
    KEYS[code] = ("f%d" % (i + 1), "", "")
KEYS[87] = ("f11", "", "")
KEYS[88] = ("f12", "", "")
_rows = {16: "qwertyuiop", 30: "asdfghjkl", 44: "zxcvbnm"}
for start, letters in _rows.items():
    for i, ch in enumerate(letters):
        KEYS[start + i] = (ch, ch, ch.upper())

SHIFT = {42, 54}
CTRL = {29, 97}
ALT = {56, 100}
CAPS = 58

# gamepad buttons -> key names (Part 19 USB gamepad support)
GAMEPAD = {
    304: "enter",   # BTN_SOUTH / A
    305: "esc",     # BTN_EAST / B
    307: "menu",    # BTN_NORTH / X
    308: "tab",     # BTN_WEST / Y
    310: "pageup", 311: "pagedown",
    314: "recents",  # BTN_SELECT
    315: "super",    # BTN_START
    316: "super",    # BTN_MODE
    544: "up", 545: "down", 546: "left", 547: "right",  # BTN_DPAD_*
}
