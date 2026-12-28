#!/usr/bin/python3
import json
import re
import sys
import urllib.request

from picker import store

SOURCE = (
    "https://raw.githubusercontent.com/Paillat-dev/discord-emojis/"
    "refs/heads/master/build/emojis.json"
)
CATEGORIES = ["people", "nature", "food", "activity", "travel", "objects", "symbols", "flags"]
SAME_TONE = re.compile(r"(?<!_tone[1-5])_tone([1-5])$")


def _base_emojis(data):
    for category in CATEGORIES:
        start, end = data["emojisByCategory"][category]
        yield from data["emojis"][start:end]


def default_entries(data):
    entries = {}
    for emoji in _base_emojis(data):
        names = entries.setdefault(emoji["surrogates"], [])
        names += [name for name in emoji["names"] if name not in names]
    return entries


def tone_variants(data):
    lookup = {}
    for emoji in _base_emojis(data):
        variants = {}
        for child_index in emoji.get("diversityChildren", []):
            child = data["emojis"][child_index]
            for name in child["names"]:
                match = SAME_TONE.search(name)
                if match:
                    variants[store.TONES[int(match[1])]] = child["surrogates"]
                    break
        if variants:
            lookup[emoji["surrogates"]] = variants
    return lookup


def merge(existing, defaults):
    merged = {symbol: list(names) for symbol, names in existing.items()}
    additions_after = {}
    previous = None
    for symbol, names in defaults.items():
        if symbol in merged:
            merged[symbol] += [name for name in names if name not in merged[symbol]]
            previous = symbol
        else:
            additions_after.setdefault(previous, []).append(symbol)

    result = {symbol: defaults[symbol] for symbol in additions_after.get(None, [])}
    for symbol, names in merged.items():
        result[symbol] = names
        for added in additions_after.get(symbol, []):
            result[added] = defaults[added]
    return result


def _load_source(arguments):
    if arguments:
        with open(arguments[0], encoding="utf-8") as file:
            return json.load(file)
    print(f"Downloading {SOURCE}")
    with urllib.request.urlopen(SOURCE, timeout=60) as response:
        return json.load(response)


def main(arguments):
    try:
        existing = store.load_emojis() if store.EMOJIS.exists() else {}
    except store.DataError as error:
        sys.exit(f"Not touching anything. Fix this first:\n  {error}")

    data = _load_source(arguments)
    emojis = merge(existing, default_entries(data))
    tones = tone_variants(data)

    store.write_atomic(store.EMOJIS, store.dump_lines(emojis))
    store.write_atomic(store.SKIN_TONES, store.dump_lines(tones))
    if not store.CONFIG.exists():
        store.write_atomic(store.CONFIG, store.dump_lines(store.DEFAULT_CONFIG))

    name_count = sum(len(names) for names in emojis.values())
    print(f"{len(emojis)} symbols, {name_count} names, {len(tones)} with skin tones")


if __name__ == "__main__":
    main(sys.argv[1:])
