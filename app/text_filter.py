import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Any
import yaml

import ahocorasick

ZERO_WIDTH = dict.fromkeys(map(ord, ["\u200b", "\u200c", "\u200d", "\ufeff"]), None)
SEP_RE = re.compile(
    r"[\s\*\u00b7\u2022\.\-\_\~\|\/\\\u3001\uff0c\u3002\uff1b;:\uff1a\(\)\[\]\{\}<>\u300a\u300b\u201c\u201d\"'`]+",
    re.UNICODE,
)


def normalize_text(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    s = s.translate(ZERO_WIDTH)
    s = s.lower()
    s = SEP_RE.sub("", s)
    return s


def load_words(path: str) -> List[str]:
    if not os.path.exists(path):
        return []
    out: List[str] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            t = line.strip()
            if not t or t.startswith("#"):
                continue
            out.append(t)
    return out


def load_policy(path: str) -> Dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}


@dataclass
class Hit:
    word: str
    level: str  # red/gray
    start: int
    end: int


class TextFilter:
    def __init__(self, red_path: str, gray_path: str, whitelist_path: str):
        self.red_path = red_path
        self.gray_path = gray_path
        self.whitelist_path = whitelist_path
        # Get policy.yml path from the same directory as red_path
        self.policy_path = os.path.join(os.path.dirname(red_path), "policy.yml")
        self._build()

    def _build(self) -> None:
        self.red = load_words(self.red_path)
        self.gray = load_words(self.gray_path)
        self.white = load_words(self.whitelist_path)
        
        # Load policy.yml
        print(f"Loading policy from: {self.policy_path}")
        print(f"Policy file exists: {os.path.exists(self.policy_path)}")
        policy = load_policy(self.policy_path)
        self.banned_names = policy.get("banned_names", [])
        self.banned_terms = policy.get("banned_terms", [])
        print(f"Loaded {len(self.banned_names)} banned names")
        print(f"Loaded {len(self.banned_terms)} banned terms")
        if self.banned_names:
            print(f"First 5 banned names: {self.banned_names[:5]}")

        A = ahocorasick.Automaton()
        # Add red and gray words
        for w in self.red:
            nw = normalize_text(w)
            if nw:
                A.add_word(nw, (w, "red"))
        for w in self.gray:
            nw = normalize_text(w)
            if nw:
                A.add_word(nw, (w, "gray"))
        # Add banned names and terms from policy.yml
        for w in self.banned_names:
            nw = normalize_text(w)
            if nw:
                A.add_word(nw, (w, "red"))
                print(f"Added banned name: {w} -> {nw}")
        for w in self.banned_terms:
            nw = normalize_text(w)
            if nw:
                A.add_word(nw, (w, "red"))
                print(f"Added banned term: {w} -> {nw}")
        A.make_automaton()
        self.A = A
        print(f"Automaton built with {len(self.red) + len(self.gray) + len(self.banned_names) + len(self.banned_terms)} words")

    def reload(self) -> None:
        self._build()

    def apply_whitelist(self, text: str) -> str:
        out = text or ""
        for w in self.white:
            if w:
                out = out.replace(w, "")
        return out

    def scan(self, text: str, user_words: List[Dict[str, Any]] = None) -> Dict:
        raw = self.apply_whitelist(text)
        nt = normalize_text(raw)

        hits: List[Hit] = []
        for end_idx, (orig, lvl) in self.A.iter(nt):
            start_idx = end_idx - len(normalize_text(orig)) + 1
            hits.append(Hit(orig, lvl, start_idx, end_idx + 1))

        # 检查用户自定义敏感词
        if user_words:
            user_A = ahocorasick.Automaton()
            for word_info in user_words:
                word = word_info.get("word", "")
                level = word_info.get("level", "red")
                nw = normalize_text(word)
                if nw:
                    user_A.add_word(nw, (word, level))
            if user_A:
                user_A.make_automaton()
                for end_idx, (orig, lvl) in user_A.iter(nt):
                    start_idx = end_idx - len(normalize_text(orig)) + 1
                    hits.append(Hit(orig, lvl, start_idx, end_idx + 1))

        hits.sort(key=lambda h: (h.start, -(h.end - h.start)))
        merged: List[Hit] = []
        last_end = -1
        for h in hits:
            if h.start >= last_end:
                merged.append(h)
                last_end = h.end
        hits = merged

        decision = "PASS"
        if any(h.level == "red" for h in hits):
            decision = "BLOCK"
        elif hits:
            decision = "REVIEW"

        lower = (raw or "").lower()
        snippets = []
        for h in hits:
            idx = lower.find(h.word.lower())
            if idx == -1:
                continue
            L = max(0, idx - 24)
            R = min(len(raw), idx + len(h.word) + 24)
            snippets.append({"word": h.word, "level": h.level, "snippet": raw[L:R]})

        return {
            "decision": decision,
            "hits": [{"word": h.word, "level": h.level} for h in hits],
            "snippets": snippets,
        }
