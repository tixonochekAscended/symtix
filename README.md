# symtix

A small emoji and symbol picker for Linux (X11, GTK 3). Press a shortcut, type to search (typos are fine), press Enter, and the symbol is pasted into the window you came from and left on the clipboard. Arrows move, Esc closes, and your most used symbols sit in the top row.

Install on Debian, Ubuntu or Mint:

```bash
sudo apt install python3-gi python3-gi-cairo python3-venv gir1.2-gtk-3.0 xclip xdotool x11-utils fonts-noto-color-emoji
git clone <repository-url> symtix
cd symtix
/usr/bin/python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python generate.py
```

Then add a custom shortcut in your desktop's keyboard settings (for example Super + .) with this command, using the full path to the folder:

```
/path/to/symtix/.venv/bin/python /path/to/symtix/symtix.py
```

If IBus takes Super + . for its own emoji panel, change the IBus shortcut in `ibus-setup`.

`generate.py` creates `emojis.json` and `config.json`. In `emojis.json`, add any string as a symbol, or add names to an existing one, for example `"¯\\_(ツ)_/¯": ["shrug", "idk"]`; rerunning `generate.py` keeps your changes. In `config.json` you can set `skin_tone` (`default`, `light`, `medium-light`, `medium`, `medium-dark`, `dark`), `emoji_font`, `emoji_size`, `text_font` and `text_size`.

Terminals get Ctrl+Shift+V. VS Code, Zed and JetBrains IDEs get Shift+Insert, which works in both the editor and the built-in terminal. Other apps with a built-in terminal get Ctrl+V, which that terminal may ignore.
