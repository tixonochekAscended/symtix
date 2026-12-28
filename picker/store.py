import json
import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EMOJIS = ROOT / "emojis.json"
CONFIG = ROOT / "config.json"
SKIN_TONES = ROOT / "skin_tones.json"
USAGE = ROOT / "usage.json"

TONES = ["default", "light", "medium-light", "medium", "medium-dark", "dark"]
DEFAULT_CONFIG = {
    "skin_tone": "default",
    "emoji_font": "Noto Color Emoji",
    "emoji_size": 17,
    "text_font": "Sans",
    "text_size": 11,
}
MIN_FONT_SIZE, MAX_FONT_SIZE = 6, 48


class DataError(Exception):
    pass


def _merge_duplicate_keys(pairs):
    merged = {}
    for key, value in pairs:
        if key in merged and isinstance(merged[key], list) and isinstance(value, list):
            merged[key] = merged[key] + [item for item in value if item not in merged[key]]
        else:
            merged[key] = value
    return merged


def _line_of(text, key):
    for needle in (json.dumps(key, ensure_ascii=False), json.dumps(key)):
        position = text.find(needle)
        if position >= 0:
            return text.count("\n", 0, position) + 1
    return 1


def _is_encodable(text):
    try:
        text.encode("utf-8")
        return True
    except UnicodeEncodeError:
        return False


def _read_json(path, **options):
    try:
        text = path.read_text(encoding="utf-8-sig")
        return text, json.loads(text, **options)
    except json.JSONDecodeError as error:
        raise DataError(
            f"{path.name}, line {error.lineno}, column {error.colno}: {error.msg}"
        ) from error
    except UnicodeDecodeError as error:
        line = error.object[: error.start].count(b"\n") + 1
        raise DataError(f"{path.name}, line {line}: not valid UTF-8") from error


def load_emojis(path=EMOJIS):
    text, data = _read_json(path, object_pairs_hook=_merge_duplicate_keys)
    if not isinstance(data, dict):
        raise DataError(f"{path.name}, line 1: the file must be one {{ ... }} object")
    for symbol, names in data.items():
        valid = (
            symbol
            and _is_encodable(symbol)
            and isinstance(names, list)
            and all(isinstance(name, str) and _is_encodable(name) for name in names)
        )
        if not valid:
            raise DataError(
                f"{path.name}, line {_line_of(text, symbol)}: {symbol!a} needs a "
                'non-empty symbol and an array of names, like ["shrug", "idk"]'
            )
    return data


def load_config(path=CONFIG):
    config = dict(DEFAULT_CONFIG)
    if not path.exists():
        return config
    _, data = _read_json(path)
    if not isinstance(data, dict):
        raise DataError(f"{path.name}, line 1: the file must be one {{ ... }} object")
    config.update(data)

    def reject(key, expected):
        raise DataError(f"{path.name}: {key} must be {expected}")

    if config["skin_tone"] not in TONES:
        reject("skin_tone", f"one of: {', '.join(TONES)}")
    for key in ("emoji_font", "text_font"):
        if not isinstance(config[key], str) or not config[key].strip():
            reject(key, "a font name")
    for key in ("emoji_size", "text_size"):
        size = config[key]
        if not isinstance(size, (int, float)) or not MIN_FONT_SIZE <= size <= MAX_FONT_SIZE:
            reject(key, f"a number from {MIN_FONT_SIZE} to {MAX_FONT_SIZE}")
    return config


def load_skin_tones(path=SKIN_TONES):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def load_usage(path=USAGE):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {symbol: [int(count), float(used)] for symbol, (count, used) in data.items()}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError, AttributeError):
        try:
            os.replace(path, path.with_name(path.name + ".bad"))
        except OSError:
            pass
        return {}


def write_atomic(path, text):
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def dump_lines(data):
    def dump(value):
        return json.dumps(value, ensure_ascii=False)

    body = ",\n".join(f"  {dump(key)}: {dump(value)}" for key, value in data.items())
    return "{\n" + body + "\n}\n"


def record_use(symbol, now, path=USAGE):
    usage = load_usage(path)
    count = usage.get(symbol, [0, 0])[0]
    usage[symbol] = [count + 1, now]
    write_atomic(path, dump_lines(usage))


def most_used(usage, emojis):
    used = [symbol for symbol in usage if symbol in emojis]
    return sorted(used, key=lambda symbol: (-usage[symbol][0], -usage[symbol][1]))
