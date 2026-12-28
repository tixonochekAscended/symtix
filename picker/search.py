import re

from rapidfuzz import process
from rapidfuzz.distance import OSA

EXACT, PREFIX, WORDS, SUBSTRING, TYPO, GAPS = range(1, 7)

SEPARATORS = re.compile(r"(?:[\s_:]|(?<![\s_:])-|-(?!\d))+")


def words_of(text):
    return [word for word in SEPARATORS.split(text.lower()) if word]


def max_typos(length):
    return 0 if length < 3 else 1 if length < 6 else 2


def _has_letters_in_order(query, text):
    remaining = iter(text)
    return all(letter in remaining for letter in query)


class Index:
    def __init__(self, emojis):
        self.symbols = list(emojis)
        self.aliases = []
        self.terms = {}
        for position, names in enumerate(emojis.values()):
            for name in names:
                words = words_of(name)
                if not words:
                    continue
                joined = "".join(words)
                alias_id = len(self.aliases)
                self.aliases.append((position, words, joined))
                for term in {joined, *words}:
                    self.terms.setdefault(term, []).append(alias_id)
        self._prefixes = {}

    def _prefix_table(self, length):
        if length not in self._prefixes:
            table = {}
            for term, alias_ids in self.terms.items():
                table.setdefault(term[:length], []).extend(alias_ids)
            self._prefixes[length] = (list(table), list(table.values()))
        return self._prefixes[length]

    def _typo_counts(self, query):
        limit = max_typos(len(query))
        counts = {}
        if not limit:
            return counts
        for length in range(max(1, len(query) - limit), len(query) + limit + 1):
            prefixes, alias_ids = self._prefix_table(length)
            for _, distance, match in process.extract(
                query, prefixes, scorer=OSA.distance, processor=None,
                score_cutoff=limit, limit=None,
            ):
                for alias_id in alias_ids[match]:
                    if distance < counts.get(alias_id, limit + 1):
                        counts[alias_id] = distance
        return counts

    def search(self, text, usage=None):
        query_words = words_of(text)
        if not query_words:
            return None
        query = "".join(query_words)
        usage = usage or {}
        typo_counts = self._typo_counts(query)
        allow_gaps = len(query) >= 3

        best = {}
        for alias_id, (position, words, joined) in enumerate(self.aliases):
            typos = 0
            if joined == query:
                tier = EXACT
            elif joined.startswith(query):
                tier = PREFIX
            elif all(any(word.startswith(part) for word in words) for part in query_words):
                tier = WORDS
            elif query in joined:
                tier = SUBSTRING
            elif alias_id in typo_counts:
                tier, typos = TYPO, typo_counts[alias_id]
            elif allow_gaps and _has_letters_in_order(query, joined):
                tier = GAPS
            else:
                continue
            score = (tier, typos, len(joined))
            if position not in best or score < best[position]:
                best[position] = score

        def rank(position):
            tier, typos, length = best[position]
            count, last_used = usage.get(self.symbols[position], (0, 0))
            return tier, typos, -count, -last_used, length, position

        return [self.symbols[position] for position in sorted(best, key=rank)]
