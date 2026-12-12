"""Local retrieval over the Markdown files in knowledge_base/ (BM25 ranking).

Why BM25 instead of an embedding model + ChromaDB?
  * The knowledge base is small (a few dozen passages). Keyword ranking works well here.
  * It needs no download, no PyTorch, and starts instantly.
The retriever is behind one class, so it can be swapped for embeddings later.

Each passage is one "## " section of a document. Results are always labelled as
general guidance, never as something the camera saw.

Telugu: knowledge_base/te/ holds a Telugu version of every section (same file name and
same "## English heading"). Telugu queries are matched against the Telugu text using
word prefixes, because Telugu words take many suffixes (అత్యవసర / అత్యవసరంలో).
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import config

STOPWORDS = set(
    "a an the and or of to in on at for with is are be was were it its this that these those "
    "i you your me my we our can could do does how what when where which who why will would "
    "should please tell about from by as if into not no so than then there they them use using "
    "also any some all just only very more most may might much many".split()
)

# Detected object labels expand into words that appear in the guidance documents.
LABEL_EXPANSION = {
    "car": "vehicle moving parked", "bus": "vehicle moving parked",
    "truck": "vehicle moving parked", "motorcycle": "vehicle moving parked",
    "bicycle": "bicycle quiet vehicle cycle", "train": "vehicle moving", "traffic light": "traffic light crossing junction",
    "stop sign": "stop sign junction", "knife": "sharp knife", "scissors": "sharp scissors",
    "dog": "dog animal", "horse": "animal", "cow": "animal", "cat": "animal",
    "chair": "furniture obstacle indoor", "dining table": "furniture table obstacle",
    "bench": "furniture bench obstacle", "couch": "furniture obstacle", "bed": "furniture",
    "oven": "hot appliance", "microwave": "hot appliance", "toaster": "hot appliance",
    "bottle": "bottle label", "cup": "cup", "person": "people nearby",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in STOPWORDS or len(w) < 2:
            continue
        # very light stemming so "vehicles" matches "vehicle"
        if len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


TE_MIN_SCORE = 3.0
TELUGU_WORD_RE = re.compile(r"[\u0C00-\u0C7F\u200C\u200D]+")


TE_STOPWORDS = set("ఈ ఆ ఒక లేదా మరియు నేను నా మీ మీరు ఏం ఏమి ఎలా ఎందుకు ఎప్పుడు ఎక్కడ ఉంది ఉన్నాయి "
                   "చేయాలి చేయగలవు చేయగలదు కూడా కాదు అని అది ఇది వారు దాని ఇక్కడ జాగ్రత్త జాగ్రత్తగా".split())


def tokenize_te(text: str) -> list[str]:
    """Telugu tokens: word prefixes of 4 and 6 letters (code points).

    Telugu adds suffixes to the end of words (అత్యవసర / అత్యవసరంలో), so matching
    the beginning of words works far better than exact words."""
    out = []
    for w in TELUGU_WORD_RE.findall(text):
        w = w.replace("\u200c", "").replace("\u200d", "")
        if w in TE_STOPWORDS or len(w) < 2:
            continue
        out.append(w[:4])
        if len(w) > 5:
            out.append(w[:6])
    return out


def has_telugu(text: str) -> bool:
    return bool(TELUGU_WORD_RE.search(text or ""))


@dataclass
class Passage:
    doc_title: str
    section: str
    text: str
    source: str
    text_te: str = ""
    title_te: str = ""

    def to_dict(self, score: float | None = None) -> dict:
        d = {"title": self.doc_title, "section": self.section, "text": self.text, "source": self.source,
             "text_te": self.text_te, "title_te": self.title_te}
        if score is not None:
            d["score"] = round(score, 3)
        return d


def load_passages(kb_dir: Path) -> list[Passage]:
    passages = []
    for path in sorted(Path(kb_dir).glob("*.md")):
        title, section, buf = path.stem, None, []

        def flush():
            body = " ".join(" ".join(buf).split())
            if section and body:
                passages.append(Passage(title, section, body, path.name))

        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                flush()
                section, buf = line[3:].strip(), []
            else:
                buf.append(line)
        flush()
    return passages


class _BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.tf = [Counter(d) for d in docs]
        df = Counter()
        for d in docs:
            df.update(set(d))
        self.avg_len = sum(map(len, docs)) / max(1, len(docs))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query_tokens: list[str], i: int) -> float:
        tf, length = self.tf[i], len(self.docs[i])
        if not length:
            return 0.0
        norm = self.k1 * (1 - self.b + self.b * length / self.avg_len)
        return sum(self.idf[q] * tf[q] * (self.k1 + 1) / (tf[q] + norm) for q in query_tokens if q in tf)


class BM25Retriever:
    def __init__(self, kb_dir: Path = config.KNOWLEDGE_BASE_DIR):
        self.passages = load_passages(kb_dir)
        # attach the Telugu version of each section (matched by file name + English heading)
        te = {(p.source, p.section): p for p in load_passages(Path(kb_dir) / "te")}
        for p in self.passages:
            twin = te.get((p.source, p.section))
            if twin:
                p.text_te, p.title_te = twin.text, twin.doc_title
        # section titles are repeated so they weigh a little more
        self.en = _BM25([tokenize(f"{p.section} {p.section} {p.text}") for p in self.passages])
        self.te = _BM25([tokenize_te(p.text_te) for p in self.passages])

    def search(self, query: str, top_k: int = 2, min_score: float | None = None) -> list[tuple[Passage, float]]:
        """English queries use word BM25 (min score 2.0); Telugu queries use prefix BM25 (min TE_MIN_SCORE)."""
        if not self.passages or not query:
            return []
        if has_telugu(query):
            index, q, threshold = self.te, tokenize_te(query), TE_MIN_SCORE
        else:
            index, q, threshold = self.en, tokenize(query), 2.0
        if min_score is not None:
            threshold = min_score
        if not q:
            return []
        scored = [(p, index.score(q, i)) for i, p in enumerate(self.passages)]
        scored = [x for x in scored if x[1] >= threshold]
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


def expand_labels(labels: list[str]) -> str:
    return " ".join(LABEL_EXPANSION.get(label, label) for label in labels)


_retriever: BM25Retriever | None = None


def get_retriever() -> BM25Retriever:
    global _retriever
    if _retriever is None:
        _retriever = BM25Retriever()
    return _retriever
