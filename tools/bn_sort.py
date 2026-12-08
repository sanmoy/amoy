"""Bengali dictionary order for song and poem titles.

This is the বর্ণমালা order used by a dictionary such as Samsad, not Unicode
code-point order. ``bn_key`` is the sort key for a Bengali title. ``list_key``
puts every Bengali title first, then any English title in case-insensitive
A–Z order. A new song or poem goes into its ``src/`` index at the place this
key gives. Then ``python3 tools/preshape.py --site`` rebuilds the served list
and the Previous and Next bars.

Alphabet: the vowels অ আ ই ঈ উ ঊ ঋ এ ঐ ও ঔ, then the consonants ক খ গ ঘ ঙ
চ ছ জ ঝ ঞ ট ঠ ড ড় ঢ ঢ় ণ ত ৎ থ দ ধ ন প ফ ব ভ ম য য় র ল শ ষ স হ. ড়, ঢ়,
and য় sit immediately after ড, ঢ, and য. The precomposed characters ড় ঢ় য়
and the same letters written with a nukta compare equal. ৎ is its own
letter between ত and থ, not ত্.

On one consonant the order is the bare consonant (the inherent অ), then
that consonant with a hasant and the conjunct that follows, then the vowel
signs া ি ী ু ূ ৃ ে ৈ ো ৌ. So কক comes before ক্ক, and both come before কা.
A reph (র্ক) is র with a hasant, so it comes before রা. A trailing hasant
(খোল্‌) is a real hasant: the zero-width non-joiner that shows it is ignored.

ং, ঃ, and ঁ come after the vowel they sit on and before the next consonant,
in the order ং, then ঃ, then ঁ. They are not a tie-break after the rest of
the word. বাংলার therefore comes before বাজিল, and বঁধু comes before বরিষ.
কাং stays with কা and still comes before কি.

Spaces and punctuation are not letters, so they are skipped, including a
leading quotation mark and a space between words. জীবনমরণ comes before
জীবন যখন because ম comes before য.

Run ``python3 tools/bn_sort.py`` to check that the song list and the poem
list are in this order.
"""

import pathlib
import re
import sys
import unicodedata

_VOWELS = "অআইঈউঊঋএঐওঔ"
_SIGNS = "ািীুূৃেৈোৌ"
_HASANT = "\u09cd"
_CONSONANTS = "কখগঘঙচছজঝঞটঠডড়ঢঢ়ণতৎথদধনপফবভমযয়রলশষসহ"
# After every vowel, before every consonant.
_MARKS = "ংঃঁ"

_SKIP = set(
    " \t\n\r\u00a0\u200c\u200d"
    ".,;:!?\"'()[]{}<>"
    "।॥‐‑‒–—―-"
    "‘’“”‚„‹›′″"
)


def _ranks(alphabet):
    return {ch: index for index, ch in enumerate(alphabet)}


_VOWEL_RANK = _ranks(_VOWELS)
_SIGN_RANK = _ranks(_SIGNS)
_CONSONANT_RANK = _ranks(_CONSONANTS)
_MARK_RANK = _ranks(_MARKS)
_INHERENT = 0
_HASANT_RANK = 1
_SIGN_BASE = 2

_KIND_VOWEL = 0
_KIND_MARK = 1
_KIND_CONSONANT = 2
_KIND_OTHER = 3


def normalize(text):
    """Fold nukta spellings together and drop joiners."""
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\u09a1\u09bc", "\u09dc")  # ড + nukta -> ড়
    text = text.replace("\u09a2\u09bc", "\u09dd")  # ঢ + nukta -> ঢ়
    text = text.replace("\u09af\u09bc", "\u09df")  # য + nukta -> য়
    text = text.replace("\u09dc", "ড়").replace("\u09dd", "ঢ়").replace("\u09df", "য়")
    return text.replace("\u200c", "").replace("\u200d", "")


def _marks(text, i):
    found = []
    n = len(text)
    while i < n and text[i] in _MARK_RANK:
        found.append((_KIND_MARK, _MARK_RANK[text[i]]))
        i += 1
    return found, i


def bn_key(text):
    """Return a tuple that sorts in Bengali dictionary order.

    A vowel letter is ``(0, rank)``. ং ঃ ঁ are ``(1, rank)``, so they come
    after vowels and before consonants. A consonant is
    ``(2, rank, vowel)``, where ``vowel`` is 0 for the inherent অ, 1 for a
    hasant, and then the vowel signs.
    """
    text = normalize(text)
    key = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in _SKIP or unicodedata.category(ch).startswith("P"):
            i += 1
            continue
        if ch in _VOWEL_RANK:
            key.append((_KIND_VOWEL, _VOWEL_RANK[ch]))
            i += 1
            marks, i = _marks(text, i)
            key.extend(marks)
            continue
        if ch in _CONSONANT_RANK:
            i += 1
            if i < n and text[i] == _HASANT:
                key.append((_KIND_CONSONANT, _CONSONANT_RANK[ch], _HASANT_RANK))
                i += 1
                continue
            marks, i = _marks(text, i)
            vowel = _INHERENT
            if i < n and text[i] in _SIGN_RANK:
                vowel = _SIGN_BASE + _SIGN_RANK[text[i]]
                i += 1
                more, i = _marks(text, i)
                marks.extend(more)
            key.append((_KIND_CONSONANT, _CONSONANT_RANK[ch], vowel))
            key.extend(marks)
            continue
        key.append((_KIND_OTHER, ord(ch)))
        i += 1
    return tuple(key)


def _song_items(index_html):
    return re.findall(r"<li>.*?</li>", index_html, re.S)


def _item_title(item):
    match = re.search(r">([^<]*)</a>", item)
    return match.group(1) if match else item


def _is_bengali(text):
    text = normalize(text)
    return any("\u0980" <= ch <= "\u09ff" for ch in text)


def list_key(text):
    """Bengali dictionary order first, then English case-insensitive A–Z."""
    if _is_bengali(text):
        return (0, bn_key(text), text)
    return (1, text.casefold(), text)


def songs_in_order(index_html):
    """The ``<li>`` entries of an index, Bengali first, then English."""
    items = _song_items(index_html)
    return sorted(items, key=lambda item: list_key(_item_title(item)))


def index_is_sorted(index_html):
    items = _song_items(index_html)
    return items == songs_in_order(index_html)


def _check_examples():
    def before(a, b):
        if not bn_key(a) < bn_key(b):
            raise SystemExit("expected %s before %s" % (a, b))

    before("অ", "আ")
    before("আ", "ক")
    before("ক", "কই")
    before("কই", "কং")
    before("কং", "কঃ")
    before("কঃ", "কঁ")
    before("কঁ", "কক")
    before("কক", "ক্ক")
    before("ক্ক", "কা")
    before("কা", "কাং")
    before("কাং", "কি")
    before("ড", "ড়")
    before("ড়", "ঢ")
    before("ঢ", "ঢ়")
    before("য", "য়")
    before("য়", "র")
    before("ত", "ৎ")
    before("ৎ", "থ")
    before("খোল্‌", "খোলো")
    before("‘আমি", "ই")
    before("বাংলার", "বাজিল")
    before("বঁধু", "বরিষ")
    before("বরিষ", "ব্যর্থ")
    before("ক্লান্তি", "কাঁদালে")
    before("জীবনমরণ", "জীবন যখন")
    if bn_key("ড়") != bn_key("ড়"):
        raise SystemExit("nukta ড় and precomposed ড় must match")
    if bn_key("য়") != bn_key("য়"):
        raise SystemExit("nukta য় and precomposed য় must match")
    if bn_key("‘আমি") != bn_key("আমি"):
        raise SystemExit("a leading quote must not change the key")
    if not list_key("খাই খাই") < list_key("Apple"):
        raise SystemExit("a Bengali title must come before an English title")
    if not list_key("apple") < list_key("Banana"):
        raise SystemExit("English titles must be case-insensitive A–Z")
    if list_key("Apple")[1] != list_key("apple")[1]:
        raise SystemExit("English case must not change the letter order")


def main(argv):
    _check_examples()
    root = pathlib.Path(__file__).resolve().parents[1]
    if len(argv) > 1:
        paths = [pathlib.Path(argv[1])]
    else:
        paths = [
            root / "src" / "songs" / "index.html",
            root / "src" / "poems" / "index.html",
        ]
    failed = False
    for path in paths:
        html = path.read_text(encoding="utf-8")
        if index_is_sorted(html):
            print("%s is in order" % path)
        else:
            print("%s is not in order" % path, file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
