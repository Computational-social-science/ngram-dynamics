"""Opt-in language rules for literal terms. Keep unmodified input as the key."""

from dataclasses import asdict, dataclass
import unicodedata


@dataclass(frozen=True)
class Language:
    control: str
    apostrophes: bool = False


LANGUAGES = {
    "en": Language("the", True), "fr": Language("le", True), "de": Language("der"),
    "it": Language("il", True), "es": Language("el"), "ru": Language("и"),
    "zh": Language("的"), "he": Language("של"),
}
CORPUS_LANGUAGES = {
    "en": "en", "en-US": "en", "en-GB": "en", "en-fiction": "en",
    "fr": "fr", "de": "de", "es": "es", "it": "it", "ru": "ru", "iw": "he", "zh": "zh",
}


# Each archived collection is requested via its explicit response label.
EDITIONS = {
    f"{base}-{edition}": (base, f"{tag}_{edition}", last)
    for base, tag in (("en", "eng"), ("en-US", "eng_us"), ("en-GB", "eng_gb"), ("en-fiction", "eng_fiction"))
    for edition, last in ((2012, 2008), (2019, 2019))
}
CORPUS_LANGUAGES.update(dict.fromkeys(EDITIONS, "en"))


@dataclass(frozen=True)
class Profile:
    language: str
    normalization: str = "NFC"
    hyphens: str = "literal"

    def validate(self, corpus):
        if (not isinstance(self.language, str) or self.language not in LANGUAGES
                or not isinstance(corpus, str) or CORPUS_LANGUAGES.get(corpus) != self.language):
            raise ValueError("Language does not match the selected corpus")
        if self.normalization not in ("NFC", "none") or self.hyphens not in ("ascii", "literal"):
            raise ValueError("Unsupported normalization or hyphen policy")
        return self

    @property
    def control(self):
        return LANGUAGES[self.language].control

    def as_dict(self):
        return asdict(self)

    def term(self, raw):
        if not isinstance(raw, str) or not 1 <= len(raw) <= 160:
            raise ValueError("Expected a term of 1 to 160 characters")
        term = unicodedata.normalize("NFC", raw) if self.normalization == "NFC" else raw
        if self.hyphens == "ascii":
            term = term.replace("‐", "-").replace("‑", "-")
        return term

    def valid_word(self, word):
        if not word or not word[0].isalnum():
            return False
        for i, char in enumerate(word):
            if char.isalnum() or unicodedata.category(char) in ("Mn", "Mc"):
                continue
            if (char in "'’" and LANGUAGES[self.language].apostrophes and i + 1 < len(word)
                    and word[i + 1].isalnum()):
                continue
            return False
        return True


def language_profile(corpus, *, normalization="NFC", hyphens="literal"):
    """Return a profile for a Viewer corpus identifier, including iw for Hebrew."""
    if not isinstance(corpus, str) or corpus not in CORPUS_LANGUAGES:
        raise ValueError("Unsupported Viewer corpus")
    return Profile(CORPUS_LANGUAGES[corpus], normalization, hyphens).validate(corpus)


def from_config(config):
    if "profile" not in config:
        return None
    data = config["profile"]
    if not isinstance(data, dict) or set(data) != {"language", "normalization", "hyphens"}:
        raise ValueError("Invalid language profile")
    return Profile(**data).validate(config["corpus"])
