"""R12: autocomplete ranking and speed."""
import statistics
import string
import time

import pytest

import gamesearch


# Test 10 (R12): p95 under 100 ms over 930 searches (requirements doc), well inside Discord's 3 s
def test_search_p95_under_100_ms():
    queries = list(string.ascii_lowercase) + ["", "the", "call of", "minecraft", "zzzz"]
    samples = []
    for _ in range(30):
        for q in queries:
            start = time.perf_counter()
            assert len(gamesearch.search(q)) <= 25        # Discord shows at most 25 choices
            samples.append(time.perf_counter() - start)
    assert statistics.quantiles(samples, n=100)[94] < 0.1


# Test 11 (R12): the best match comes first, with its icon
@pytest.mark.parametrize("query, first", [
    ("minecraft", "Minecraft"),      # exact match beats "Minecraft Dungeons"
    ("MINECRAFT", "Minecraft"),      # case-insensitive
    ("tetris", "Tetris"),            # beats "Tetris Effect"
    ("among us", "Among Us"),        # two words
    ("age", "Age of War"),           # names starting with the query come before a word match
    ("alley", "The Alley"),          # a word match comes before a plain substring match
    ("zzzz-no-such-game", None),     # no match: empty list
])
def test_best_match_first(query, first):
    results = gamesearch.search(query)
    if first is None:
        assert results == []
        assert gamesearch.get_icon_url(query) is None
    else:
        assert results[0]["name"] == first
        assert gamesearch.get_icon_url(first).startswith("https://cdn.discordapp.com/app-icons/")
