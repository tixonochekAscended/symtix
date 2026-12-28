import subprocess
import time

TERMINALS = {
    "gnome-terminal", "gnome-terminal-server", "xfce4-terminal", "mate-terminal",
    "tilix", "terminator", "konsole", "kitty", "alacritty", "wezterm",
    "org.wezfurlong.wezterm", "com.mitchellh.ghostty", "ghostty", "xterm", "uxterm",
    "urxvt", "st", "st-256color", "ptyxis", "org.gnome.ptyxis", "kgx",
}
IDES = {
    "code", "code-oss", "code - insiders", "codium", "vscodium", "cursor", "windsurf",
    "dev.zed.zed",
}
IDE_PREFIXES = ("jetbrains-",)
DESKTOPS = {"nemo-desktop"}


def _output_of(*command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def active_window():
    output = _output_of("xdotool", "getactivewindow")
    return int(output) if output and output.isdigit() else None


def _window_classes(window):
    output = _output_of("xprop", "-id", str(window), "WM_CLASS")
    if not output or "=" not in output:
        return set()
    return {name.strip(' "').lower() for name in output.split("=", 1)[1].split(",")}


def _is_ide(classes):
    return bool(classes & IDES) or any(name.startswith(IDE_PREFIXES) for name in classes)


def _copy(text, selection):
    subprocess.run(
        ["xclip", "-selection", selection], input=text.encode(),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
    )


def deliver(text, window):
    _copy(text, "clipboard")
    if window is None:
        return
    classes = _window_classes(window)
    if not classes or classes & DESKTOPS:
        return
    if _is_ide(classes):
        _copy(text, "primary")
        keys = "shift+Insert"
    elif classes & TERMINALS:
        keys = "ctrl+shift+v"
    else:
        keys = "ctrl+v"
    _output_of("xdotool", "windowactivate", "--sync", str(window))
    if active_window() != window:
        return
    time.sleep(0.05)
    _output_of("xdotool", "key", "--clearmodifiers", keys)
