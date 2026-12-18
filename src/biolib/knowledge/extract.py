"""Transparent abstract-level relation extraction baseline.

This is intentionally a rule-based, no-LLM baseline. It extracts only explicit active-voice
sentences whose subject and object are recognisable molecular symbols and whose species is
unambiguous in the abstract. Every emitted record is marked ``pending_verification`` and
carries its source sentence and limitations. A skipped sentence is not a negative result.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from ..evidence import Claim, EvidenceType, EffectDirection, ReviewStatus


@dataclass
class ExtractionOutcome:
    claims: list[Claim] = field(default_factory=list)
    sentences_scanned: int = 0
    skipped_ambiguous_context: int = 0
    reason: str = ""
    matches: list[dict[str, Any]] = field(default_factory=list)


_ALIASES = {
    "tp53": "p53", "p53": "p53", "tumor protein p53": "p53", "tumour protein p53": "p53",
    "mdm2": "MDM2", "hdm2": "MDM2", "mdm4": "MDM4", "mdmx": "MDM4",
    "cdkn1a": "CDKN1A", "waf1": "CDKN1A", "cip1": "CDKN1A", "p21": "CDKN1A",
    "rb1": "RB1", "e2f1": "E2F1", "cdk2": "CDK2", "ccne1": "CCNE1",
    "mTOR": "MTOR", "mtor": "MTOR", "akt": "AKT1", "akt1": "AKT1",
    "ampk": "PRKAA1", "prkaa1": "PRKAA1", "pten": "PTEN", "myc": "MYC",
    "kras": "KRAS", "braf": "BRAF", "mapk1": "MAPK1", "erk": "MAPK1",
    "hif1a": "HIF1A", "vegf": "VEGFA", "vegfa": "VEGFA", "bcl2": "BCL2",
    "bax": "BAX", "casp3": "CASP3", "nfkb1": "NFKB1", "nf-kb": "NFKB1",
    "nf-κb": "NFKB1", "foxo3": "FOXO3", "foxo3a": "FOXO3", "becn1": "BECN1",
    "sqstm1": "SQSTM1", "p62": "SQSTM1", "ulk1": "ULK1", "atg5": "ATG5",
    "jak2": "JAK2", "stat3": "STAT3", "mtorC1": "MTOR", "s6k1": "RPS6KB1",
    "rps6kb1": "RPS6KB1", "eif4e": "EIF4E", "gpx4": "GPX4", "slc7a11": "SLC7A11",
    "nrf2": "NFE2L2", "nfe2l2": "NFE2L2", "keap1": "KEAP1", "hsp90": "HSP90AA1",
}

_SYMBOL_RE = r"(?:p\d{2,3}|[A-Z][A-Z0-9-]{1,12}|[A-Za-z]{2,}[0-9]+[A-Za-z0-9-]*|[a-z]+[A-Z][A-Za-z0-9]*)"
_STRICT_SYMBOL = re.compile(rf"^{_SYMBOL_RE}$")

_ACTIVATE = ("activates", "activate", "activated", "induces", "induce", "induced", "promotes", "promote", "promoted", "increases", "increase", "increased", "upregulates", "upregulate", "upregulated", "enhances", "enhance", "enhanced", "stabilizes", "stabilize", "stabilized")
_INHIBIT = ("inhibits", "inhibit", "inhibited", "suppresses", "suppress", "suppressed", "blocks", "block", "blocked", "reduces", "reduce", "reduced", "decreases", "decrease", "decreased", "downregulates", "downregulate", "downregulated", "attenuates", "attenuate", "attenuated", "represses", "repress", "repressed")
_ALL_VERBS = "|".join(sorted(set(_ACTIVATE + _INHIBIT), key=len, reverse=True))
_NOUN_BRIDGE = r"(?:directly\s+|strongly\s+|potently\s+)?(?:the\s+)?(?:(?:expression|transcription|activity|function|levels?|phosphorylation|degradation|stability|binding)\s+of\s+)?"
_SUBJECT = rf"(?P<subj>{_SYMBOL_RE})"
_OBJECT = rf"(?P<obj>{_SYMBOL_RE})"

_ACTIVE_RE = re.compile(
    rf"(?<![A-Za-z0-9_-]){_SUBJECT}\s+{_NOUN_BRIDGE}(?P<verb>{_ALL_VERBS})\s+{_NOUN_BRIDGE}{_OBJECT}(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_NO_EFFECT_RE = re.compile(
    rf"(?<![A-Za-z0-9_-]){_SUBJECT}\s+(?:had|has|showed|shows|exerts?|exerted)?\s*no\s+(?:significant\s+)?(?:effect|influence|impact)\s+on\s+{_NOUN_BRIDGE}{_OBJECT}(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_NO_CHANGE_RE = re.compile(
    rf"(?<![A-Za-z0-9_-]){_SUBJECT}\s+did\s+not\s+(?:(?:significantly|directly)\s+)?(?:affect|alter|change|modify|regulate)\s+{_NOUN_BRIDGE}{_OBJECT}(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

_HUMAN = re.compile(r"\b(humans?|hum(?:a|e)n|patients?|clinical|men|women|hela|hepg2|hek293)\b", re.IGNORECASE)
_MOUSE = re.compile(r"\b(mice|mouse|murine|murin[ae]|mefs?|embryonic fibroblasts?|dpc|e\d{1,2}\.5)\b", re.IGNORECASE)
_HUMAN_MODEL = re.compile(r"\b(cell lines?|cultured cells?|in vitro|cell culture|tumor cells?|tumour cells?|cancer cells?)\b", re.IGNORECASE)
_MOUSE_MODEL = re.compile(r"\b(mice|mouse|murine|in vivo|embryos?|mefs?|dpc)\b", re.IGNORECASE)
_CLINICAL_MODEL = re.compile(r"\b(patients?|cohort|clinical samples?|biopsies|tumou?rs? from)\b", re.IGNORECASE)


def _normalize_symbol(token: str) -> str:
    cleaned = token.strip("-_")
    lowered = cleaned.lower()
    if lowered in _ALIASES:
        return _ALIASES[lowered]
    # Common case-insensitive gene symbols preserve a recognised canonical case where known.
    if cleaned.upper() in _ALIASES:
        return _ALIASES[cleaned.upper()]
    if cleaned.lower() in _ALIASES:
        return _ALIASES[cleaned.lower()]
    return cleaned


def _valid_symbol(token: str) -> bool:
    """The enclosing regex is case-insensitive for verbs; symbols stay case-sensitive."""

    return bool(_STRICT_SYMBOL.fullmatch(token)) or token in _ALIASES


def _at_clause_start(sentence: str, start: int) -> bool:
    """Require the symbol to be the grammatical subject, not an object inside a noun phrase.

    This rejects a sentence such as "inhibition of the regulator MDM2 increased p53": the
    matched surface order is symbol-then-verb, but the causal intervention is the inhibition,
    not MDM2 itself. Only sentence start, clause punctuation, or an explicit subordinating
    conjunction is accepted as the left boundary.
    """

    prefix = sentence[:start].rstrip()
    if not prefix or prefix[-1] in ",;:([—–-":
        return True
    return bool(re.search(r"(?i)\b(?:that|whether|whereas|while|because|although|but|and|or|show|shows|suggest|suggests|demonstrate|demonstrates|indicate|indicates)\s*$", prefix))


def _sentence_context(sentence: str, whole: str) -> tuple[str, str] | None:
    for text in (sentence, whole):
        human = bool(_HUMAN.search(text))
        mouse = bool(_MOUSE.search(text))
        if human and not mouse:
            species = "Homo sapiens"
        elif mouse and not human:
            species = "Mus musculus"
        elif not human and not mouse:
            continue
        else:
            return None
        # Model is taken from the same evidence text, never from outside the abstract.
        if _MOUSE_MODEL.search(text):
            model = "in vivo or primary mouse system (abstract-level)"
        elif _CLINICAL_MODEL.search(text):
            model = "human clinical samples (abstract-level)"
        elif _HUMAN_MODEL.search(text):
            model = "cell culture (abstract-level)"
        else:
            model = "experimental system not specified in abstract"
        return species, model
    return None


def _sentences(text: str) -> list[str]:
    # Keep decimals and abbreviations intact enough for the short abstract sentences we parse.
    collapsed = re.sub(r"\s+", " ", text or "").strip()
    # Gene symbols may start a sentence in lowercase (p53, mTOR, eif4E), so do not require
    # an uppercase lookahead. Decimal points have no following whitespace and remain intact.
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-Za-z0-9(])", collapsed) if part.strip()]


def _claim_id(key: str) -> str:
    return "EXT-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def extract_claims(paper: dict[str, Any]) -> ExtractionOutcome:
    title = paper.get("title") or ""
    abstract = paper.get("abstract") or ""
    whole = f"{title} {abstract}".strip()
    outcome = ExtractionOutcome(reason="no abstract available")
    if not abstract.strip():
        return outcome
    pmid = str(paper.get("pmid") or "").strip() or None
    doi = str(paper.get("doi") or "").strip() or None
    if not (pmid or doi):
        outcome.reason = "source record has neither PMID nor DOI"
        return outcome
    source_id = pmid or paper.get("source_id") or doi
    outcome.reason = "completed"
    seen: set[tuple[str, str, str, str]] = set()
    for sentence in _sentences(abstract):
        outcome.sentences_scanned += 1
        matches: list[tuple[str, str, str, str]] = []
        for regex in (_NO_EFFECT_RE, _NO_CHANGE_RE):
            for match in regex.finditer(sentence):
                if _valid_symbol(match.group("subj")) and _valid_symbol(match.group("obj")):
                    matches.append(("no_effect_on", _normalize_symbol(match.group("subj")), _normalize_symbol(match.group("obj")), match.group(0)))
        for match in _ACTIVE_RE.finditer(sentence):
            if not (_valid_symbol(match.group("subj")) and _valid_symbol(match.group("obj"))):
                continue
            if not _at_clause_start(sentence, match.start("subj")):
                continue
            prefix = sentence[max(0, match.start("verb") - 36):match.start("verb")].lower()
            if re.search(r"(?:\bnot|\bnever|\bneither|\bfailed\s+to|\bwithout|\bno\s+significant)\s*$", prefix):
                continue
            verb = match.group("verb").lower()
            relation = "activates" if verb in _ACTIVATE else "inhibits"
            matches.append((relation, _normalize_symbol(match.group("subj")), _normalize_symbol(match.group("obj")), match.group(0)))
        for relation, subject, obj, matched in matches:
            if subject == obj or not subject or not obj:
                continue
            key = (relation, subject.lower(), obj.lower(), sentence)
            if key in seen:
                continue
            context = _sentence_context(sentence, whole)
            if context is None:
                outcome.skipped_ambiguous_context += 1
                continue
            seen.add(key)
            species, model = context
            direction = EffectDirection.increase if relation == "activates" else (
                EffectDirection.decrease if relation == "inhibits" else EffectDirection.no_change
            )
            stable = f"{source_id}|{sentence}|{relation}|{subject}|{obj}"
            claim = Claim(
                claim_id=_claim_id(stable),
                subject=subject,
                relation=relation,
                object=obj,
                intervention=f"effect reported for {subject} on {obj} in the source sentence",
                comparator="reported comparator is not resolved beyond the abstract sentence",
                outcome=obj,
                species=species,
                experimental_model=model,
                measurement=sentence,
                effect_direction=direction,
                evidence_type=EvidenceType.experimental,
                doi=doi,
                pmid=pmid,
                source_location="PubMed abstract" if pmid and paper.get("source") == "pubmed" else "source abstract",
                review_status=ReviewStatus.pending_verification,
                assumptions=[
                    f"the phrase '{matched}' is an active-voice statement that {subject} changes {obj} in the reported direction",
                    "the abstract sentence is interpreted without resolving isoforms, cell type or dose",
                ],
                limitations=[
                    "only the returned abstract was processed; full text, figures and supplementary methods were not accessed",
                    "automated rule-based extraction; direction, causality and effect magnitude require manual verification",
                    f"species assigned from {'the sentence' if _HUMAN.search(sentence) or _MOUSE.search(sentence) else 'the abstract'}; experimental model is an abstract-level classification",
                    "no effect size, uncertainty interval, dose or time window is recorded because the extractor does not infer them",
                ],
            )
            outcome.claims.append(claim)
            outcome.matches.append({"claim_id": claim.claim_id, "subject": subject, "relation": relation, "object": obj, "sentence": sentence})
    if not outcome.claims and outcome.reason == "completed":
        outcome.reason = "no unambiguous active-voice relation matched"
    return outcome


__all__ = ["ExtractionOutcome", "extract_claims"]
