"""Pure string operations, kept separate from the web layer so they are easy to test.

Every operation takes a string and returns a string. Operations register themselves
in OPERATIONS via the @operation decorator, so the API and tests discover them
automatically.
"""

from collections.abc import Callable
import re
from itertools import groupby

Operation = Callable[[str], str]

OPERATIONS: dict[str, Operation] = {}

VOWELS = set("aeiouAEIOU")


def operation(name: str) -> Callable[[Operation], Operation]:
    """Register a function as a named operation. Its docstring becomes the description."""

    def register(func: Operation) -> Operation:
        if name in OPERATIONS:
            raise ValueError(f"Duplicate operation name: {name}")
        OPERATIONS[name] = func
        return func

    return register


def describe(name: str) -> str:
    doc = OPERATIONS[name].__doc__ or ""
    return doc.strip().splitlines()[0] if doc.strip() else ""


def _words(text: str) -> list[str]:
    """Split on single spaces, keeping empty words so runs of spaces survive a round trip."""
    return text.split(" ")


# --- Case -------------------------------------------------------------------


@operation("uppercase")
def uppercase(text: str) -> str:
    """Convert every character to upper case."""
    return text.upper()


@operation("lowercase")
def lowercase(text: str) -> str:
    """Convert every character to lower case."""
    return text.lower()


@operation("swapcase")
def swapcase(text: str) -> str:
    """Swap upper case to lower case and vice versa."""
    return text.swapcase()


@operation("title_case")
def title_case(text: str) -> str:
    """Capitalise the first letter of each space-separated word, lower-case the rest."""
    return " ".join(word[:1].upper() + word[1:].lower() for word in _words(text))


@operation("alternating_case")
def alternating_case(text: str) -> str:
    """Lower case at even positions, upper case at odd positions (0-indexed)."""
    return "".join(c.lower() if i % 2 == 0 else c.upper() for i, c in enumerate(text))


# --- Reordering -------------------------------------------------------------


@operation("reverse")
def reverse(text: str) -> str:
    """Reverse the whole string."""
    return text[::-1]


@operation("odd_then_even")
def odd_then_even(text: str) -> str:
    """The 1st, 3rd, 5th... characters, followed by the 2nd, 4th, 6th..."""
    return text[0::2] + text[1::2]


@operation("even_then_odd")
def even_then_odd(text: str) -> str:
    """The 2nd, 4th, 6th... characters, followed by the 1st, 3rd, 5th..."""
    return text[1::2] + text[0::2]


@operation("reverse_words")
def reverse_words(text: str) -> str:
    """Reverse the order of space-separated words, keeping each word intact."""
    return " ".join(reversed(_words(text)))


@operation("reverse_each_word")
def reverse_each_word(text: str) -> str:
    """Reverse the letters inside each space-separated word, keeping word order."""
    return " ".join(word[::-1] for word in _words(text))


@operation("sort_chars")
def sort_chars(text: str) -> str:
    """Sort all characters by code point."""
    return "".join(sorted(text))


# --- Ciphers ----------------------------------------------------------------


def _shift_letter(c: str, shift: int) -> str:
    if "a" <= c <= "z":
        return chr((ord(c) - ord("a") + shift) % 26 + ord("a"))
    if "A" <= c <= "Z":
        return chr((ord(c) - ord("A") + shift) % 26 + ord("A"))
    return c


@operation("rot13")
def rot13(text: str) -> str:
    """Shift each ASCII letter 13 places; applying it twice returns the original."""
    return "".join(_shift_letter(c, 13) for c in text)


@operation("atbash")
def atbash(text: str) -> str:
    """Mirror the alphabet for ASCII letters: a<->z, b<->y, and so on."""

    def mirror(c: str) -> str:
        if "a" <= c <= "z":
            return chr(ord("z") - (ord(c) - ord("a")))
        if "A" <= c <= "Z":
            return chr(ord("Z") - (ord(c) - ord("A")))
        return c

    return "".join(mirror(c) for c in text)


@operation("pig_latin")
def pig_latin(text: str) -> str:
    """Pig Latin per word: 'hello' -> 'ellohay', 'apple' -> 'appleway'."""

    def convert(word: str) -> str:
        if not word:
            return word
        if word[0] in VOWELS:
            return word + "way"
        for i, c in enumerate(word):
            if c in VOWELS:
                return word[i:] + word[:i] + "ay"
        return word + "ay"

    return " ".join(convert(word) for word in _words(text))


# --- Filtering and compression ---------------------------------------------


@operation("remove_vowels")
def remove_vowels(text: str) -> str:
    """Remove a, e, i, o, u (either case)."""
    return "".join(c for c in text if c not in VOWELS)


@operation("dedupe")
def dedupe(text: str) -> str:
    """Keep only the first occurrence of each character."""
    return "".join(dict.fromkeys(text))


@operation("run_length_encode")
def run_length_encode(text: str) -> str:
    """Run-length encode consecutive repeats, leaving out counts of 1: 'aaabcc' -> '3ab2c'."""
    runs = ((char, len(list(group))) for char, group in groupby(text))
    return "".join(f"{n if n > 1 else ''}{char}" for char, n in runs)


@operation("run_length_decode")
def run_length_decode(text: str) -> str:
    """Undo run_length_encode: '3ab2c' -> 'aaabcc'. A character with no count before it means a run of 1."""
    result = []
    count = ""
    for c in text:
        if c.isdigit():
            count += c
        else:
            result.append(c * int(count or 1))
            count = ""
    return "".join(result)


# --- Naming styles and construction -----------------------------------------


@operation("snake_case")
def snake_case(text: str) -> str:
    """Lower-case words joined by underscores, splitting camelCase too: 'helloWorld' -> 'hello_world'."""
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
    return "_".join(word.lower() for word in spaced.split())


@operation("camel_case")
def camel_case(text: str) -> str:
    """camelCase: 'hello big world' -> 'helloBigWorld'."""
    words = text.split()
    if not words:
        return ""
    first, *rest = words
    return first.lower() + "".join(w[:1].upper() + w[1:].lower() for w in rest)


@operation("palindromise")
def palindromise(text: str) -> str:
    """Make the shortest mirror palindrome by appending the reversed prefix: 'abc' -> 'abcba'."""
    return text + text[:-1][::-1]


@operation("slugify")
def slugify(text: str) -> str:
    """URL slug built on snake_case: 'Hello, World!' -> 'hello-world'."""
    kept = "".join(c for c in text if c.isalnum() or c.isspace())
    # Lower-case before snake_case so "iPhone" stays one word instead of "i-phone".
    return snake_case(kept.lower()).replace("_", "-")
