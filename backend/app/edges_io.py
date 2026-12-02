"""Parsing of gene-gene interaction lists (simulated or exported from STRING)."""

import re

import pandas as pd

from app.analysis import AnalysisInputError, CsvSource, _read_csv


_TAXON_PREFIX = re.compile(r"^\d+\.")


def _id_key(identifier: str) -> str:
    """STRING IDs look like '9606.ENSP00000269305'; compare them without the taxon prefix."""
    return _TAXON_PREFIX.sub("", identifier.strip())


def load_id_map(source: CsvSource) -> dict[str, str]:
    """Read an ID -> gene symbol mapping.

    Accepts STRING's ``<taxon>.protein.info`` file (``#string_protein_id``, ``preferred_name``,
    ...) or any table whose first two columns are the identifier and the gene symbol.
    Taxon prefixes are ignored. Later duplicates of an ID are ignored.
    """
    df = _read_csv(source, dtype=str)
    if df.shape[1] < 2:
        raise AnalysisInputError("ID mapping needs two columns: identifier, gene symbol.")
    cols = {c.strip().lower().lstrip("#"): c for c in df.columns}
    id_col = cols.get("string_protein_id") or df.columns[0]
    symbol_col = cols.get("preferred_name") or df.columns[1]
    mapping: dict[str, str] = {}
    for raw_id, symbol in zip(df[id_col], df[symbol_col], strict=True):
        if isinstance(raw_id, str) and isinstance(symbol, str) and symbol.strip():
            key = _id_key(raw_id)
            if key:
                mapping.setdefault(key, symbol.strip())
    if not mapping:
        raise AnalysisInputError("ID mapping file contains no usable rows.")
    return mapping


def load_edges(source: CsvSource) -> pd.DataFrame:
    """Parse an edge list without ID mapping (see ``load_edges_with_report``)."""
    return load_edges_with_report(source)[0]


def load_edges_with_report(
    source: CsvSource, id_map: dict[str, str] | None = None
) -> tuple[pd.DataFrame, int]:
    """Return (edges, n_unmapped). Edges with an ID missing from ``id_map`` are dropped.

    DataFrame with columns gene_a, gene_b, score (score may be NaN).

    Accepted layouts (comma, tab or semicolon separated, with header):
      * gene_a, gene_b[, score]
      * any two ID columns followed by an optional numeric score column, e.g. STRING's
        "#node1  node2 ... combined_score" export. STRING scores on a 0-1000 scale are
        rescaled to 0-1.
    Self-loops and duplicate (undirected) edges are removed.
    """
    df = _read_csv(source, dtype=str)
    if df.shape[1] < 2:
        raise AnalysisInputError("Edge list needs at least two columns (gene_a, gene_b).")

    cols = {c.strip().lower().lstrip("#"): c for c in df.columns}
    a_col = cols.get("gene_a") or cols.get("node1") or df.columns[0]
    b_col = cols.get("gene_b") or cols.get("node2") or df.columns[1]
    score_col = cols.get("score") or cols.get("combined_score")
    if score_col is None and df.shape[1] >= 3:
        candidate = df.columns[-1]
        if pd.to_numeric(df[candidate], errors="coerce").notna().all():
            score_col = candidate

    out = pd.DataFrame(
        {
            "gene_a": df[a_col].astype(str).str.strip(),
            "gene_b": df[b_col].astype(str).str.strip(),
            "score": pd.to_numeric(df[score_col], errors="coerce") if score_col else float("nan"),
        }
    )
    normalize_string_scores = out["score"].max(skipna=True) > 1
    n_unmapped = 0
    if id_map is not None:
        mapped_a = out.gene_a.map(lambda g: id_map.get(_id_key(g)))
        mapped_b = out.gene_b.map(lambda g: id_map.get(_id_key(g)))
        keep = mapped_a.notna() & mapped_b.notna()
        missing_keys = {
            tuple(sorted((_id_key(a), _id_key(b))))
            for a, b, ma, mb in zip(out.gene_a, out.gene_b, mapped_a, mapped_b, strict=True)
            if pd.isna(ma) or pd.isna(mb)
        }
        n_unmapped = len(missing_keys)
        out = out.assign(gene_a=mapped_a, gene_b=mapped_b)[keep]
        if out.empty:
            raise AnalysisInputError(
                "No edges left after ID mapping: none of the edge identifiers were found "
                "in the mapping file."
            )
    out = out[(out.gene_a != "") & (out.gene_b != "") & (out.gene_a != out.gene_b)]
    if normalize_string_scores:
        out["score"] = out["score"] / 1000.0

    # undirected: keep one row per unordered pair
    key = out.apply(lambda r: tuple(sorted((r.gene_a, r.gene_b))), axis=1)
    out = out.loc[~key.duplicated()].reset_index(drop=True)
    if out.empty:
        raise AnalysisInputError("Edge list contains no valid edges.")
    return out, n_unmapped
