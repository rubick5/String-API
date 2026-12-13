"""Unit tests for app.operations. No web server needed, so these run in milliseconds."""

import pytest

from app.operations import OPERATIONS, describe

# (operation, input, expected). Every operation must appear at least once;
# test_every_operation_has_examples enforces that.
CASES = [
    ("reverse", "hello", "olleh"),
    ("reverse", "a b", "b a"),
    ("uppercase", "Hello, World!", "HELLO, WORLD!"),
    ("lowercase", "Hello, World!", "hello, world!"),
    ("swapcase", "HeLLo", "hEllo"),
    ("title_case", "hELLO big WORLD", "Hello Big World"),
    ("title_case", "two  spaces", "Two  Spaces"),
    ("alternating_case", "abcdef", "aBcDeF"),
    ("alternating_case", "a b", "a b"),
    ("odd_then_even", "abcdef", "acebdf"),
    ("odd_then_even", "abcde", "acebd"),
    ("even_then_odd", "abcdef", "bdface"),
    ("even_then_odd", "abcde", "bdace"),
    ("reverse_words", "the quick fox", "fox quick the"),
    ("reverse_each_word", "the quick fox", "eht kciuq xof"),
    ("sort_chars", "banana", "aaabnn"),
    ("sort_chars", "bA", "Ab"),
    ("rot13", "Hello", "Uryyb"),
    ("rot13", "abc xyz!", "nop klm!"),
    ("atbash", "abc XYZ", "zyx CBA"),
    ("atbash", "hello!", "svool!"),
    ("pig_latin", "hello", "ellohay"),
    ("pig_latin", "apple", "appleway"),
    ("pig_latin", "string", "ingstray"),
    ("pig_latin", "rhythm", "rhythmay"),
    ("pig_latin", "hello apple", "ellohay appleway"),
    ("remove_vowels", "Programming Is Fun", "Prgrmmng s Fn"),
    ("dedupe", "mississippi", "misp"),
    ("dedupe", "aAa", "aA"),
    ("run_length_encode", "aaabcc", "3ab2c"),
    ("run_length_encode", "abc", "abc"),
    ("run_length_decode", "3a1b2c", "aaabcc"),
    ("run_length_decode", "12a", "aaaaaaaaaaaa"),
    ("snake_case", "Hello World", "hello_world"),
    ("snake_case", "helloBigWorld", "hello_big_world"),
    ("snake_case", "  Many   Spaces Here ", "many_spaces_here"),
    ("camel_case", "hello big world", "helloBigWorld"),
    ("camel_case", "HELLO WORLD", "helloWorld"),
    ("camel_case", "   ", ""),
    ("palindromise", "abc", "abcba"),
    ("palindromise", "a", "a"),
    ("slugify", "Hello, World!", "hello-world"),
    ("slugify", "iPhone 15 Review", "iphone-15-review"),
]


@pytest.mark.parametrize(("name", "text", "expected"), CASES)
def test_operation_examples(name: str, text: str, expected: str) -> None:
    assert OPERATIONS[name](text) == expected


def test_operation_count() -> None:
    assert len(OPERATIONS) == 23


def test_every_operation_has_examples() -> None:
    covered = {name for name, _, _ in CASES}
    missing = set(OPERATIONS) - covered
    assert not missing, f"Operations without test cases: {sorted(missing)}"


def test_every_operation_has_a_description() -> None:
    for name in OPERATIONS:
        assert describe(name), f"{name} has no docstring"


@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_empty_string_gives_empty_string(name: str) -> None:
    assert OPERATIONS[name]("") == ""


@pytest.mark.parametrize("name", sorted(OPERATIONS))
def test_always_returns_a_string(name: str) -> None:
    assert isinstance(OPERATIONS[name]("Some Mixed input 123 !?"), str)


# Properties: things that should hold for any input, checked on a varied sample.
SAMPLES = ["", "a", "ab", "Hello, World!", "  spaced  out  ", "MiXeD 123 ñ é", "aaaa"]


@pytest.mark.parametrize("text", SAMPLES)
@pytest.mark.parametrize("name", ["reverse", "rot13", "atbash", "swapcase", "uppercase"])
def test_self_inverse(name: str, text: str) -> None:
    op = OPERATIONS[name]
    assert op(op(text)) == text


@pytest.mark.parametrize("text", SAMPLES)
@pytest.mark.parametrize(
    "name", ["reverse", "odd_then_even", "even_then_odd", "sort_chars", "rot13", "atbash"]
)
def test_is_a_permutation_or_same_length(name: str, text: str) -> None:
    assert len(OPERATIONS[name](text)) == len(text)


@pytest.mark.parametrize("text", SAMPLES)
def test_palindromise_produces_palindrome(text: str) -> None:
    result = OPERATIONS["palindromise"](text)
    assert result == result[::-1]


@pytest.mark.parametrize("text", SAMPLES)
def test_dedupe_has_no_repeats(text: str) -> None:
    result = OPERATIONS["dedupe"](text)
    assert len(result) == len(set(result))


# Texts without digits: digits in the input would be read back as counts.
ROUND_TRIP_SAMPLES = [s for s in SAMPLES if not any(c.isdigit() for c in s)] + ["aaabcc", "a" * 12]


@pytest.mark.parametrize("text", ROUND_TRIP_SAMPLES)
def test_run_length_round_trip(text: str) -> None:
    encoded = OPERATIONS["run_length_encode"](text)
    assert OPERATIONS["run_length_decode"](encoded) == text
