"""Authoritative biological database ingestion (Phase III).

Raw records stay in the runtime workspace with their version and licence; only small,
normalised public facts and provenance are placed in the static snapshot.
"""

from .connectors import (
    AuthorityBatch, fetch_gocam, fetch_reactome, fetch_rhea, fetch_signor,
    parse_gocam, parse_reactome_event, parse_rhea_text, parse_signor_tsv,
)

__all__ = [
    "AuthorityBatch", "fetch_gocam", "fetch_reactome", "fetch_rhea", "fetch_signor",
    "parse_gocam", "parse_reactome_event", "parse_rhea_text", "parse_signor_tsv",
]
