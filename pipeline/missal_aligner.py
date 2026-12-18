#!/usr/bin/env python3
"""
Reusable programmatic OCR restoration for noisy pre-1931 hOCR Missal scans.

Nothing in this module is slice specific. It provides:

* `weighted_edit` / `similarity`: edit distance with cheap OCR confusion pairs
  (`u`/`n`, `h`/`b`, `c`/`e`, `ii`/`n`, ...).
* `align_words` / `restore_from_reference`: token alignment of an OCR passage
  against a clean reference passage (Douay-Rheims verses for Scripture readings
  and Biblical chants, or already ingested Roman Missal text for recurring
  prayers and chants). Only OCR-plausible substitutions are applied, so edition
  specific wording and printed liturgical incipits are preserved.
* `TokenCorrector`: lexicon plus bigram language model repair of residual
  unknown tokens (used after reference alignment).
* `ReferenceCorpus`: lazy loader of the in-repo reference material.

Pure Python standard library only.
"""

from __future__ import annotations

import difflib
import json
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

import missal_lexicon

_TOKEN_SPLIT_RE = re.compile(r"[A-Za-z][A-Za-z'\u2019*]*(?:[\"*]+(?=[\s,.;:!?]|$))?|[^A-Za-z]+")
_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z'\u2019*]*[\"*]*$")

# Pairs that ABBYY commonly confuses on this scan. Order does not matter.
_CONFUSION_PAIRS: Tuple[str, ...] = (
    "un", "hb", "ce", "co", "eo", "il", "it", "lt", "ft", "fs", "sa", "ao", "oa", "rt", "vy", "gq",
    "uv", "kh", "ji", "tf", "ei", "ae", "ou", "cr", "sf", "ij", "wv", "ra", "ma", "ne", "nr", "tl",
    "li", "hl", "bl", "dc", "ts", "ie", "yp", "pq", "bt", "ho", "uo", "ac", "ec", "oe", "au",
)
_CONFUSION_COST: Dict[Tuple[str, str], float] = {}
for _p in _CONFUSION_PAIRS:
    _CONFUSION_COST[(_p[0], _p[1])] = 0.45
    _CONFUSION_COST[(_p[1], _p[0])] = 0.45
# Multi-character confusions, applied as substitution of 1 char by 2 chars (and back).
_DIGRAPH_COST: Dict[Tuple[str, str], float] = {
    ("n", "ii"): 0.4, ("m", "rn"): 0.4, ("m", "in"): 0.5, ("w", "vv"): 0.4, ("d", "cl"): 0.5,
    ("h", "li"): 0.5, ("h", "ll"): 0.6, ("b", "li"): 0.6, ("u", "ii"): 0.5, ("k", "lc"): 0.6,
    ("th", "tb"): 0.3,
}
_DROP_CHEAP = set("ilt'")  # often lost or invented by the scanner


@lru_cache(maxsize=400000)
def weighted_edit(a: str, b: str) -> float:
    """Weighted Levenshtein distance between two lowercase strings (OCR confusion aware)."""
    if a == b:
        return 0.0
    la, lb = len(a), len(b)
    if not la or not lb:
        return float(la or lb)
    d = [[0.0] * (lb + 1) for _ in range(la + 1)]
    for i in range(1, la + 1):
        d[i][0] = d[i - 1][0] + (0.6 if a[i - 1] in _DROP_CHEAP else 1.0)
    for j in range(1, lb + 1):
        d[0][j] = d[0][j - 1] + (0.6 if b[j - 1] in _DROP_CHEAP else 1.0)
    for i in range(1, la + 1):
        ca = a[i - 1]
        for j in range(1, lb + 1):
            cb = b[j - 1]
            sub = d[i - 1][j - 1] + (0.0 if ca == cb else (0.25 if ca == "*" else _CONFUSION_COST.get((ca, cb), 1.0)))
            dele = d[i - 1][j] + (0.6 if ca in _DROP_CHEAP else 1.0)
            ins = d[i][j - 1] + (0.6 if cb in _DROP_CHEAP else 1.0)
            best = min(sub, dele, ins)
            if i >= 2:
                dg = _DIGRAPH_COST.get((cb, a[i - 2:i]))
                if dg is not None:
                    best = min(best, d[i - 2][j - 1] + dg)
            if j >= 2:
                dg = _DIGRAPH_COST.get((ca, b[j - 2:j]))
                if dg is not None:
                    best = min(best, d[i - 1][j - 2] + dg)
            d[i][j] = best
    return d[la][lb]


def similarity(a: str, b: str) -> float:
    """OCR-aware similarity in [0, 1]."""
    a, b = a.lower(), b.lower()
    longest = max(len(a), len(b))
    if longest == 0:
        return 1.0
    return max(0.0, 1.0 - weighted_edit(a, b) / longest)


def tokenize(text: str) -> List[str]:
    """Split into alternating word and non-word tokens (lossless)."""
    return _TOKEN_SPLIT_RE.findall(text)


def _is_word(tok: str) -> bool:
    return bool(_WORD_RE.match(tok))


def _norm(tok: str) -> str:
    return tok.lower().replace("\u2019", "'").strip("'")


def _is_known(low: str, vocab: Set[str]) -> bool:
    if "*" in low:
        return False
    if low in vocab:
        return True
    return low.endswith("'s") and low[:-2] in vocab  # possessives such as `Virgin's`, `God's`


def _match_case(src: str, rep: str) -> str:
    if len(src) > 1 and src.isupper() and rep[:1].islower():
        return rep.upper()
    if src[:1].isupper() and rep[:1].islower():
        return rep[:1].upper() + rep[1:]
    return rep


# ----------------------------------------------------------------------------
# Reference corpora
# ----------------------------------------------------------------------------

class ReferenceCorpus:
    """Lazy loader of clean in-repo reference material for OCR restoration."""

    def __init__(self, repo_root: Path, *, exclude_missal_prefixes: Sequence[str] = ("04_",)) -> None:
        self.repo_root = Path(repo_root)
        self.exclude_missal_prefixes = tuple(exclude_missal_prefixes)
        self.dr_verses: Dict[Tuple[str, int, int], str] = {}
        self.en_vocab: Set[str] = set()
        self.en_freq: Counter[str] = Counter()
        self.en_bigrams: Counter[Tuple[str, str]] = Counter()
        self.la_vocab: Set[str] = set(missal_lexicon.MISSAL_LATIN_WORDS)
        self.la_freq: Counter[str] = Counter()
        self.la_bigrams: Counter[Tuple[str, str]] = Counter()
        self.missal_en_passages: List[Tuple[str, str]] = []
        self.missal_la_passages: List[Tuple[str, str]] = []
        self._load()

    def _feed(self, text: str, freq: Counter, bigrams: Counter) -> None:
        words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z']*", text)]
        freq.update(words)
        bigrams.update(zip(words, words[1:]))

    def _load(self) -> None:
        works = self.repo_root / "corpus" / "works"
        self.en_vocab = set(missal_lexicon.MISSAL_ENGLISH_WORDS)
        for work in ("douay-rheims", "catechism-of-trent", "baltimore-catechism"):
            wdir = works / work
            if not wdir.is_dir():
                continue
            for jp in sorted(wdir.glob("*.json")):
                if jp.name == "manifest.json":
                    continue
                raw = json.loads(jp.read_text(encoding="utf-8"))
                items: List[Dict[str, Any]] = [n for n in raw.get("nodes", []) if isinstance(n, dict)]
                osis = raw.get("osis")
                chapters = raw.get("chapters")
                if isinstance(chapters, dict):
                    for ch_s, vdict in chapters.items():
                        if not isinstance(vdict, dict):
                            continue
                        for v_s, vobj in vdict.items():
                            if isinstance(vobj, dict):
                                items.append(vobj)
                                if work == "douay-rheims" and isinstance(osis, str) and ch_s.isdigit() and v_s.isdigit():
                                    self.dr_verses[(osis, int(ch_s), int(v_s))] = str(vobj.get("text") or "")
                for it in items:
                    for fld in ("text", "title", "question"):
                        val = it.get(fld)
                        if isinstance(val, str):
                            self.en_vocab.update(t.lower() for t in re.findall(r"[A-Za-z]+", val))
                            if work == "douay-rheims" and fld == "text":
                                self._feed(val, self.en_freq, self.en_bigrams)
        mdir = works / "roman-missal"
        if mdir.is_dir():
            for jp in sorted(mdir.glob("*.json")):
                if jp.name == "manifest.json" or jp.name.startswith(self.exclude_missal_prefixes):
                    continue
                for node in json.loads(jp.read_text(encoding="utf-8")).get("nodes", []):
                    nid = str(node.get("id") or "")
                    for fld, passages, freq, bigrams in (
                        ("text", self.missal_en_passages, self.en_freq, self.en_bigrams),
                        ("latin_text", self.missal_la_passages, self.la_freq, self.la_bigrams),
                    ):
                        val = node.get(fld)
                        if isinstance(val, str) and len(val) > 20:
                            passages.append((nid, val))
                            self._feed(val, freq, bigrams)
        self.la_vocab.update(self.la_freq)


# ----------------------------------------------------------------------------
# Token alignment against a reference passage
# ----------------------------------------------------------------------------

def align_words(ocr: Sequence[str], ref: Sequence[str], sure: Optional[Set[int]] = None) -> List[Tuple[int, int]]:
    """
    Return monotone (ocr_index, ref_index) pairs. Exact matches anchor the alignment.
    Gaps with the same number of words on both sides are paired one to one (their OCR
    indices are added to `sure`), other gaps of comparable size use a similarity DP.
    """
    sm = difflib.SequenceMatcher(None, list(ocr), list(ref), autojunk=False)
    pairs: List[Tuple[int, int]] = []
    last_i = last_j = 0
    blocks = sm.get_matching_blocks()
    for bi, bj, size in blocks:
        gi, gj = bi - last_i, bj - last_j
        if gi > 0 and gi == gj and gi <= 6 and last_i > 0 and size > 0:
            for k in range(gi):
                pairs.append((last_i + k, last_j + k))
                if sure is not None:
                    sure.add(last_i + k)
        elif gi > 0 and gj > 0 and gi <= 14 and gj <= 14 and abs(gi - gj) <= max(3, gi // 2):
            dp_pairs = _gap_dp(ocr, ref, last_i, bi, last_j, bj)
            pairs.extend(dp_pairs)
            if sure is not None and last_i > 0 and size > 0:
                sure.update(oi for oi, rj in dp_pairs if similarity(ocr[oi], ref[rj]) >= 0.45)
        for k in range(size):
            pairs.append((bi + k, bj + k))
        last_i, last_j = bi + size, bj + size
    return pairs


def _gap_dp(ocr: Sequence[str], ref: Sequence[str], i0: int, i1: int, j0: int, j1: int) -> List[Tuple[int, int]]:
    n, m = i1 - i0, j1 - j0
    gap = 0.55
    cost = [[0.0] * (m + 1) for _ in range(n + 1)]
    back = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        cost[i][0] = i * gap
        back[i][0] = 1
    for j in range(1, m + 1):
        cost[0][j] = j * gap
        back[0][j] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = 1.0 - similarity(ocr[i0 + i - 1], ref[j0 + j - 1])
            options = (cost[i - 1][j - 1] + s, cost[i - 1][j] + gap, cost[i][j - 1] + gap)
            k = min(range(3), key=lambda x: options[x])
            cost[i][j] = options[k]
            back[i][j] = k
    out: List[Tuple[int, int]] = []
    i, j = n, m
    while i > 0 and j > 0:
        k = back[i][j]
        if k == 0:
            out.append((i0 + i - 1, j0 + j - 1))
            i -= 1
            j -= 1
        elif k == 1:
            i -= 1
        else:
            j -= 1
    out.reverse()
    return out


_DIVINE_PRONOUNS = {"he", "him", "his", "himself", "thee", "thou", "thy", "thine", "whom", "who", "i", "me", "my"}
_INCIPIT_RE = re.compile(
    r"^((?:At\s+that\s+time|In\s+those\s+days|In\s+that\s+day|Brethren|Dearly\s+beloved|My\s+brethren|Beloved)[,;:.\s]*)",
    re.IGNORECASE,
)


def restore_from_reference(
    ocr_text: str,
    ref_text: str,
    vocab: Set[str],
    *,
    min_similarity: float = 0.42,
    valid_word_max_cost: float = 0.95,
    trust_gaps: bool = True,
) -> Tuple[str, int, int]:
    """
    Restore OCR errors in `ocr_text` using `ref_text`. Returns (text, replaced, matched).
    Valid dictionary words that differ from the reference are kept unless the difference is
    a plausible single OCR confusion, which preserves edition specific wording.
    `trust_gaps` pairs equal-size unmatched gaps one to one (use only for Scripture, where the
    reference is the same passage).
    """
    prefix = ""
    body = ocr_text
    m = _INCIPIT_RE.match(ocr_text)
    if m:
        prefix, body = m.group(1), ocr_text[m.end():]
    toks = tokenize(body)
    word_idx = [i for i, t in enumerate(toks) if _is_word(t)]
    ref_words = [t for t in tokenize(ref_text) if _is_word(t)]
    if len(word_idx) < 3 or len(ref_words) < 3:
        return ocr_text, 0, 0
    r_norm = [_norm(w) for w in ref_words]
    ref_set = set(r_norm)
    k = 0
    while k + 1 < len(word_idx):  # rejoin words split by a lost line-end hyphen, e.g. `Be fore` -> `Before`
        a, b = _norm(toks[word_idx[k]]), _norm(toks[word_idx[k + 1]])
        between = "".join(toks[word_idx[k] + 1:word_idx[k + 1]])
        if a + b in ref_set and (a not in ref_set or b not in ref_set) and between.strip() == "":
            toks[word_idx[k]] = toks[word_idx[k]] + toks[word_idx[k + 1]]
            for z in range(word_idx[k] + 1, word_idx[k + 1] + 1):
                toks[z] = ""
            del word_idx[k + 1]
        k += 1
    o_norm = [_norm(toks[i]) for i in word_idx]
    sure: Set[int] = set()
    pairs = align_words(o_norm, r_norm, sure)
    replaced = 0
    matched = 0
    for oi, rj in pairs:
        o, r = o_norm[oi], r_norm[rj]
        if o == r:
            matched += 1
            continue
        cost = weighted_edit(o, r)
        sim = 1.0 - cost / max(len(o), len(r))
        known = _is_known(o, vocab)
        if known and (cost > valid_word_max_cost or len(o) < 3):
            continue
        if (o.startswith(r) or r.startswith(o)) and abs(len(o) - len(r)) >= 3 and "*" not in o:
            continue  # a different word form, not an OCR error
        wordlike = len(o) >= 4 and re.search(r"[aeiouy]", o) is not None
        if not known and sim < (0.5 if (trust_gaps and oi in sure) else min_similarity):
            if not (trust_gaps and oi in sure and not wordlike and sim >= 0.0):
                continue
        rep = ref_words[rj]
        src = toks[word_idx[oi]]
        if rep.lower() in _DIVINE_PRONOUNS or rep.isupper() or src.isupper():
            rep = _match_case(src, rep)  # the Missal capitalizes pronouns for God, the scan is the authority
        elif rep[:1].islower() and src[:1].isupper() and oi > 0 and not re.search(r"[.!?:]\s*$", "".join(toks[:word_idx[oi]])):
            pass  # mid-sentence capital is an OCR artefact, keep the clean reference case
        else:
            rep = _match_case(src, rep) if rep[:1].islower() else rep
        toks[word_idx[oi]] = rep
        replaced += 1
    if trust_gaps:
        paired = {oi for oi, _ in pairs}
        for oi, i in enumerate(word_idx):
            if oi not in paired and len(toks[i]) == 1 and toks[i].lower() not in {"a", "i", "o"}:
                toks[i] = ""
    return re.sub(r" {2,}", " ", prefix + "".join(toks)), replaced, matched


def dr_reference_text(corpus: ReferenceCorpus, targets: Iterable[str], *, pad: int = 1) -> str:
    """Concatenate Douay-Rheims verses named by `douay-rheims:<OSIS>.<ch>.<v>` targets (plus padding)."""
    spans: Dict[Tuple[str, int], List[int]] = defaultdict(list)
    for t in targets:
        if not t.startswith("douay-rheims:"):
            continue
        parts = t.split(":", 1)[1].split(".")
        if len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
            spans[(parts[0], int(parts[1]))].append(int(parts[2]))
    out: List[str] = []
    for (osis, ch), verses in spans.items():
        lo, hi = max(1, min(verses) - pad), max(verses) + pad
        for v in range(lo, hi + 1):
            txt = corpus.dr_verses.get((osis, ch, v))
            if txt:
                out.append(txt)
    return " ".join(out)


# ----------------------------------------------------------------------------
# Reference passage search (already ingested Roman Missal text)
# ----------------------------------------------------------------------------

class PassageFinder:
    """Find the best clean passage for a noisy paragraph through fuzzy word overlap."""

    def __init__(self, passages: Sequence[Tuple[str, str]], vocab: Set[str]) -> None:
        self.passages = list(passages)
        self.vocab = vocab
        self._words: List[Set[str]] = []
        self._index: Dict[str, List[int]] = defaultdict(list)
        for k, (_, txt) in enumerate(self.passages):
            ws = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", txt)}
            self._words.append(ws)
            for w in ws:
                self._index[w].append(k)

    def best(self, text: str, *, min_overlap: float = 0.5, min_words: int = 6) -> Optional[Tuple[str, str]]:
        ws = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", text)]
        if len(ws) < min_words:
            return None
        hits: Counter[int] = Counter()
        uniq = set(ws)
        for w in uniq:
            for k in self._index.get(w, ()):  # exact (non-corrupted) words vote for passages
                hits[k] += 1
        if not hits:
            return None
        k, score = hits.most_common(1)[0]
        overlap = score / max(1, len(uniq))
        if overlap < min_overlap or score < min_words:
            return None
        return self.passages[k]


# ----------------------------------------------------------------------------
# Lexicon plus bigram corrector
# ----------------------------------------------------------------------------

def _trigrams(word: str) -> Set[str]:
    padded = f"^{word}$"
    return {padded[i:i + 3] for i in range(len(padded) - 2) if "*" not in padded[i:i + 3]}


def low_star(tok: str) -> int:
    return tok.count("*")


class TokenCorrector:
    """Repair isolated unknown words with OCR-aware lexicon neighbours ranked by a bigram model."""

    def __init__(self, vocab: Set[str], freq: Counter, bigrams: Counter, protected: Optional[Set[str]] = None) -> None:
        self.vocab = vocab
        self.freq = freq
        self.bigrams = bigrams
        self.protected = protected or set()
        self._post: Dict[str, List[str]] = defaultdict(list)
        self._short: Dict[int, List[str]] = defaultdict(list)
        for w in sorted(vocab):
            if len(w) <= 3:
                self._short[len(w)].append(w)
            for tg in _trigrams(w):
                self._post[tg].append(w)
        self._cache: Dict[Tuple[str, str, str], Optional[str]] = {}

    def candidates(self, tok: str) -> List[Tuple[float, str]]:
        n = len(tok)
        pool: Set[str] = set()
        if n <= 3:
            for ln in range(max(1, n - 1), n + 2):
                pool.update(self._short.get(ln, ()))
        else:
            votes: Counter[str] = Counter()
            for tg in _trigrams(tok):
                for w in self._post.get(tg, ()):
                    votes[w] += 1
            need = max(2, int(0.3 * (n + 2 - 2 * low_star(tok))))
            pool.update(w for w, c in votes.items() if c >= need and abs(len(w) - n) <= 3)
        scored: List[Tuple[float, str]] = []
        for w in pool:
            c = weighted_edit(tok, w)
            if c <= max(1.0, 0.65 * n):
                scored.append((c, w))
        return scored

    def correct(self, tok: str, prev: str = "", nxt: str = "") -> Optional[str]:
        low = _norm(tok)
        key = (low, prev, nxt)
        if key in self._cache:
            return self._cache[key]
        result: Optional[str] = None
        if low and not _is_known(low, self.vocab) and low not in self.protected and len(low) >= 2:
            ranked: List[Tuple[float, float, float, str]] = []
            for c, w in self.candidates(low):
                left = math.log(1 + self.bigrams.get((prev, w), 0)) if prev else 0.0
                right = math.log(1 + self.bigrams.get((w, nxt), 0)) if nxt else 0.0
                score = c - 0.06 * math.log(1 + self.freq.get(w, 0)) - 0.3 * left - 0.3 * right
                ranked.append((score, c, left + right, w))
            ranked.sort()
            if ranked:
                score, cost, ctx, word = ranked[0]
                gap = (ranked[1][0] - score) if len(ranked) > 1 else 9.0
                limit = 1.0 if ctx < 1.5 else (1.4 if ctx < 3.0 else 2.1)
                if cost <= limit and gap >= 0.35:
                    result = word
        self._cache[key] = result
        return result

    def _merge_split_words(self, toks: List[str]) -> None:
        widx = [i for i, t in enumerate(toks) if _is_word(t)]
        k = 0
        while k + 1 < len(widx):
            i, j = widx[k], widx[k + 1]
            a, b = _norm(toks[i]), _norm(toks[j])
            joined = a + b
            if (
                toks[i + 1:j] == [" "]
                and joined in self.vocab
                and not (_is_known(a, self.vocab) and _is_known(b, self.vocab))
                and len(joined) >= 6
            ):
                toks[i] = toks[i] + toks[j]
                for z in range(i + 1, j + 1):
                    toks[z] = ""
                del widx[k + 1]
            else:
                k += 1

    def correct_text(self, text: str) -> Tuple[str, List[str]]:
        toks = tokenize(text)
        self._merge_split_words(toks)
        widx = [i for i, t in enumerate(toks) if _is_word(t)]
        unresolved: List[str] = []
        for pos, i in enumerate(widx):
            tok = toks[i]
            low = _norm(tok)
            if not low or _is_known(low, self.vocab) or low in self.protected:
                continue
            prev = _norm(toks[widx[pos - 1]]) if pos else ""
            nxt = _norm(toks[widx[pos + 1]]) if pos + 1 < len(widx) else ""
            rep = self.correct(tok, prev, nxt)
            if rep:
                toks[i] = _match_case(tok, rep)
            else:
                unresolved.append(tok)
        return "".join(toks), unresolved
