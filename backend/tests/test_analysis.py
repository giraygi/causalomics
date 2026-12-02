import io

import numpy as np
import pandas as pd
import pytest
from scipy import special, stats

from app.analysis import (
    AnalysisInputError,
    benjamini_hochberg,
    differential_expression,
    load_annotation,
    load_expression,
    resolve_design,
)
from app.simulate import simulate


@pytest.fixture(scope="module")
def sim():
    return simulate(seed=7)


def _annotation_series(sim):
    return sim.annotation.set_index("sample")["group"]


# --------------------------------------------------------------------------- #
# Statistics on simulated data with a known truth
# --------------------------------------------------------------------------- #
def test_detects_planted_genes(sim):
    result, design = differential_expression(sim.expression, _annotation_series(sim))
    assert design.reference == "control" and design.comparison == "treated"

    significant = set(result.loc[result.p_adjusted < 0.05, "gene"])
    planted = set(sim.true_up) | set(sim.true_down)
    # sensitivity: (almost) all planted genes found
    assert len(planted & significant) >= 18
    # specificity: few false discoveries among the 180 null genes
    assert len(significant - planted) <= 3


def test_fold_change_sign_and_size(sim):
    result, _ = differential_expression(sim.expression, _annotation_series(sim))
    lfc = result.set_index("gene")["log2_fold_change"]
    assert (lfc[sim.true_up] > 1.0).all()
    assert (lfc[sim.true_down] < -1.0).all()
    # effect was simulated as +/-2 on the log2 scale
    assert lfc[sim.true_up].mean() == pytest.approx(2.0, abs=0.4)


def test_reference_group_flips_sign(sim):
    ann = _annotation_series(sim)
    a, _ = differential_expression(sim.expression, ann, reference_group="control")
    b, _ = differential_expression(sim.expression, ann, reference_group="treated")
    merged = a.merge(b, on="gene", suffixes=("_a", "_b"))
    np.testing.assert_allclose(merged.log2_fold_change_a, -merged.log2_fold_change_b)
    np.testing.assert_allclose(merged.p_value_a, merged.p_value_b)


def test_matches_scipy_welch_for_one_gene():
    expr = pd.DataFrame(
        [[1.0, 2.0, 3.0, 10.0, 12.0, 14.0]],
        index=["G1"],
        columns=["a1", "a2", "a3", "b1", "b2", "b3"],
    )
    ann = pd.Series(["A", "A", "A", "B", "B", "B"], index=expr.columns)
    result, _ = differential_expression(expr, ann, log_transform=False)
    from scipy import stats

    expected = stats.ttest_ind([10, 12, 14], [1, 2, 3], equal_var=False)
    assert result.loc[0, "p_value"] == pytest.approx(expected.pvalue)
    assert result.loc[0, "log2_fold_change"] == pytest.approx(10.0)


def test_zero_variance_gene_gets_nan_and_is_excluded_from_fdr():
    expr = pd.DataFrame(
        [[5.0] * 6, [1.0, 2.0, 3.0, 10.0, 12.0, 14.0]],
        index=["FLAT", "G2"],
        columns=["a1", "a2", "a3", "b1", "b2", "b3"],
    )
    ann = pd.Series(["A"] * 3 + ["B"] * 3, index=expr.columns)
    result, _ = differential_expression(expr, ann, log_transform=False)
    result = result.set_index("gene")
    assert np.isnan(result.loc["FLAT", "p_value"])
    assert np.isnan(result.loc["FLAT", "p_adjusted"])
    # only one valid test -> adjusted equals raw
    assert result.loc["G2", "p_adjusted"] == pytest.approx(result.loc["G2", "p_value"])


# --------------------------------------------------------------------------- #
# Benjamini-Hochberg
# --------------------------------------------------------------------------- #
def test_bh_known_values():
    p = [0.01, 0.04, 0.03, 0.20]
    # sorted: 0.01*4/1=0.04, 0.03*4/2=0.06, 0.04*4/3=0.0533 -> monotone 0.0533, 0.20*4/4=0.2
    expected = [0.04, 0.053333, 0.053333, 0.20]
    np.testing.assert_allclose(benjamini_hochberg(p), expected, atol=1e-6)


def test_bh_matches_statsmodels():
    statsmodels = pytest.importorskip("statsmodels.stats.multitest")
    rng = np.random.default_rng(0)
    p = rng.uniform(size=500) ** 2
    ours = benjamini_hochberg(p)
    theirs = statsmodels.multipletests(p, method="fdr_bh")[1]
    np.testing.assert_allclose(ours, theirs)


def test_bh_handles_nan_and_bounds():
    adj = benjamini_hochberg([0.5, np.nan, 0.9, 1.0])
    assert np.isnan(adj[1])
    assert np.nanmax(adj) <= 1.0


# --------------------------------------------------------------------------- #
# Input validation
# --------------------------------------------------------------------------- #
EXPR_CSV = "gene,s1,s2,s3,s4\nG1,1,2,3,4\nG2,5,6,7,8\n"
ANN_CSV = "sample,group\ns1,A\ns2,A\ns3,B\ns4,B\n"


def test_parsers_accept_valid_files():
    expr = load_expression(io.StringIO(EXPR_CSV))
    ann = load_annotation(io.StringIO(ANN_CSV))
    assert expr.shape == (2, 4)
    assert ann["s3"] == "B"


def test_parsers_accept_tab_separated_bytes():
    expr = load_expression(EXPR_CSV.replace(",", "\t").encode())
    assert list(expr.columns) == ["s1", "s2", "s3", "s4"]


@pytest.mark.parametrize(
    "csv, message",
    [
        ("gene,s1,s2\nG1,1,x\n", "Non-numeric"),
        ("gene,s1,s2\nG1,1,\n", "missing value"),
        ("gene,s1,s2\nG1,1,2\nG1,3,4\n", "Duplicate gene"),
        ("gene\nG1\n", "at least one sample"),
    ],
)
def test_expression_validation(csv, message):
    with pytest.raises(AnalysisInputError, match=message):
        load_expression(io.StringIO(csv))


def test_sample_without_group_is_rejected():
    expr = load_expression(io.StringIO(EXPR_CSV))
    ann = load_annotation(io.StringIO("sample,group\ns1,A\ns2,A\ns3,B\n"))
    with pytest.raises(AnalysisInputError, match="without a group"):
        resolve_design(expr, ann)


def test_three_groups_rejected():
    expr = load_expression(io.StringIO(EXPR_CSV))
    ann = load_annotation(io.StringIO("sample,group\ns1,A\ns2,B\ns3,C\ns4,C\n"))
    with pytest.raises(AnalysisInputError, match="Exactly two groups"):
        resolve_design(expr, ann)


def test_group_with_single_sample_rejected():
    expr = load_expression(io.StringIO(EXPR_CSV))
    ann = load_annotation(io.StringIO("sample,group\ns1,A\ns2,B\ns3,B\ns4,B\n"))
    with pytest.raises(AnalysisInputError, match="at least 2"):
        resolve_design(expr, ann)


def test_negative_values_with_log_transform_rejected():
    expr = load_expression(io.StringIO("gene,s1,s2,s3,s4\nG1,-1,2,3,4\n"))
    ann = load_annotation(io.StringIO(ANN_CSV))
    with pytest.raises(AnalysisInputError, match="Negative values"):
        differential_expression(expr, ann)
    # works when the data are declared as already log-transformed
    result, _ = differential_expression(expr, ann, log_transform=False)
    assert len(result) == 1


def test_unknown_reference_group_rejected():
    expr = load_expression(io.StringIO(EXPR_CSV))
    ann = load_annotation(io.StringIO(ANN_CSV))
    with pytest.raises(AnalysisInputError, match="not found"):
        resolve_design(expr, ann, reference_group="Z")


def test_load_id_map_ignores_empty_normalized_ids():
    from app.edges_io import load_id_map

    mapping = load_id_map(b"id,symbol\n9606.,EMPTY\n9606.A,ALPHA\n")
    assert mapping == {"A": "ALPHA"}


@pytest.mark.parametrize("target", [0.01, 0.1, 1.0, 10.0])
def test_trigamma_inverse_converges(target):
    from app.analysis import _trigamma_inverse

    assert special.polygamma(1, _trigamma_inverse(target)) == pytest.approx(
        target, rel=1e-8
    )

# --------------------------------------------------------------------------- #
# Moderated (limma-style) statistics
# --------------------------------------------------------------------------- #
def test_fit_f_dist_recovers_known_prior():
    from app.analysis import fit_f_dist

    rng = np.random.default_rng(0)
    df, d0, s0_sq = 10, 4.0, 0.25
    true_var = s0_sq * d0 / rng.chisquare(d0, 20000)  # scaled inverse chi-square prior
    sample_var = true_var * rng.chisquare(df, 20000) / df
    est_s0, est_d0 = fit_f_dist(sample_var, df)
    assert est_s0 == pytest.approx(s0_sq, rel=0.1)
    assert est_d0 == pytest.approx(d0, rel=0.1)


def test_fit_f_dist_homogeneous_variances_give_infinite_prior_df():
    from app.analysis import fit_f_dist

    rng = np.random.default_rng(1)
    variances = rng.chisquare(8, 5000) / 8  # all genes share variance 1
    s0_sq, d0 = fit_f_dist(variances, 8)
    # (practically) no variance heterogeneity: infinite or very large prior df
    assert d0 > 100 and s0_sq == pytest.approx(1.0, rel=0.05)


def test_moderated_t_matches_hand_computation():
    from app.analysis import fit_f_dist, moderated_t_test

    rng = np.random.default_rng(2)
    sd = np.exp(rng.normal(0, 0.7, 300))[:, None]  # genes differ in variance
    ref, cmp_ = rng.normal(0, 1, (300, 4)) * sd, rng.normal(0.5, 1, (300, 4)) * sd
    t, p = moderated_t_test(ref, cmp_)
    pooled = (ref.var(axis=1, ddof=1) * 3 + cmp_.var(axis=1, ddof=1) * 3) / 6
    s0_sq, d0 = fit_f_dist(pooled, 6)
    post = (d0 * s0_sq + 6 * pooled) / (d0 + 6)
    expected_t = (cmp_.mean(1) - ref.mean(1)) / np.sqrt(post * (1 / 4 + 1 / 4))
    assert t == pytest.approx(expected_t)
    assert p == pytest.approx(2 * stats.t.sf(np.abs(expected_t), 6 + d0))


@pytest.mark.parametrize("usable_count", [0, 1, 2])
def test_moderated_t_falls_back_when_fewer_than_three_genes_are_usable(usable_count):
    rows = [
        [1.0, 3.0, 2.0, 6.0],
        [2.0, 4.0, 5.0, 9.0],
    ][:usable_count]
    rows.append([5.0, 5.0, 5.0, 5.0])
    genes = [f"G{i}" for i in range(len(rows))]
    expr = pd.DataFrame(
        rows,
        index=genes,
        columns=["a1", "a2", "b1", "b2"],
    )
    ann = pd.Series(["A", "A", "B", "B"], index=expr.columns)

    result, _ = differential_expression(
        expr,
        ann,
        log_transform=False,
        method="moderated",
    )
    result = result.set_index("gene")

    assert np.isnan(result.loc[genes[-1], "t_statistic"])
    assert np.isnan(result.loc[genes[-1], "p_value"])
    if usable_count:
        expected = stats.ttest_ind(
            expr.iloc[:usable_count, 2:].to_numpy(),
            expr.iloc[:usable_count, :2].to_numpy(),
            axis=1,
            equal_var=True,
        )
        np.testing.assert_allclose(
            result.loc[genes[:usable_count], "t_statistic"],
            expected.statistic,
        )
        np.testing.assert_allclose(
            result.loc[genes[:usable_count], "p_value"],
            expected.pvalue,
        )


def test_moderation_shrinks_extreme_variances_and_helps_small_n():
    """With 3 vs 3 samples a lucky tiny variance gives a huge ordinary t; moderation tempers it."""
    from app.analysis import moderated_t_test

    rng = np.random.default_rng(3)
    ref, cmp_ = rng.normal(0, 1, (2000, 3)), rng.normal(0, 1, (2000, 3))  # no true effects
    t_ord = stats.ttest_ind(cmp_, ref, axis=1, equal_var=True).statistic
    t_mod, _ = moderated_t_test(ref, cmp_)
    assert np.abs(t_mod).max() < np.abs(t_ord).max()
    assert t_mod.std() < t_ord.std()


def test_moderated_method_end_to_end_and_validation():
    from app.simulate import simulate

    sim = simulate(seed=5)
    ann = sim.annotation.set_index("sample")["group"]
    welch, _ = differential_expression(sim.expression, ann, "control", method="welch")
    mod, _ = differential_expression(sim.expression, ann, "control", method="moderated")
    planted = set(sim.true_up) | set(sim.true_down)
    assert len(set(mod[mod.p_adjusted < 0.05].gene) & planted) >= 0.8 * len(planted)
    # same fold changes, different p-values
    a, b = welch.set_index("gene"), mod.set_index("gene").loc[welch.gene]
    assert a.log2_fold_change.to_numpy() == pytest.approx(b.log2_fold_change.to_numpy())
    assert not np.allclose(a.p_value, b.p_value)
    with pytest.raises(AnalysisInputError, match="Unknown method"):
        differential_expression(sim.expression, ann, "control", method="nope")


def test_load_id_map_and_edge_mapping_unit():
    from app.edges_io import load_edges_with_report, load_id_map

    mapping = load_id_map(b"#string_protein_id\tpreferred_name\n9606.A\tTP53\n9606.B\tMDM2\n")
    assert mapping == {"A": "TP53", "B": "MDM2"}  # taxon prefix is ignored
    edges, n_unmapped = load_edges_with_report(
        b"protein1,protein2,combined_score\n9606.A,9606.B,950\n9606.B,9606.A,950\n9606.A,9606.Z,10\n",
        id_map=mapping,
    )
    assert n_unmapped == 1 and len(edges) == 1  # A-B and B-A collapse to one edge
    assert list(edges.loc[0, ["gene_a", "gene_b"]]) == ["TP53", "MDM2"]
    assert edges.loc[0, "score"] == pytest.approx(0.95)


def test_string_score_scale_includes_unmapped_rows():
    from app.edges_io import load_edges_with_report

    edges, n_unmapped = load_edges_with_report(
        b"protein1,protein2,combined_score\nA,B,1\nA,Z,500\n",
        id_map={"A": "TP53", "B": "MDM2"},
    )

    assert n_unmapped == 1
    assert edges.loc[0, "score"] == pytest.approx(0.001)


def test_whitespace_separated_string_download_is_parsed():
    from app.edges_io import load_edges

    edges = load_edges(b"protein1 protein2 combined_score\n9606.A 9606.B 900\n")
    assert len(edges) == 1 and edges.loc[0, "score"] == pytest.approx(0.9)


def test_string_converter_taxon_roundtrip():
    from app.edges_io import load_edges_with_report, load_id_map
    from app.simulate import to_string_format

    edges = pd.DataFrame(
        {"gene_a": ["G1", "G1", "G2"], "gene_b": ["G2", "G3", "G3"], "score": [0.9, 0.5, 0.7]}
    )
    links, info = to_string_format(edges, taxon="10090", id_prefix="ENSMUSPSIM")
    assert "10090.ENSMUSPSIM000001" in links
    mapped, n_unmapped = load_edges_with_report(links.encode(), id_map=load_id_map(info.encode()))
    assert n_unmapped == 3 and len(mapped) == 3
    assert {tuple(sorted(r)) for r in mapped[["gene_a", "gene_b"]].to_numpy()} == {
        ("G1", "G2"), ("G1", "G3"), ("G2", "G3"),
    }


@pytest.mark.parametrize(
    ("folder", "taxon", "prefix"),
    [("sample", "9606", "ENSPSIM"), ("sample2", "10090", "ENSMUSPSIM")],
)
def test_committed_string_samples_match_their_edges(folder, taxon, prefix):
    """The STRING-style sample files must stay in sync with edges.csv (skipped outside the repo)."""
    from pathlib import Path

    from app.simulate import to_string_format

    directory = Path(__file__).resolve().parents[2] / "data" / folder
    if not (directory / "string_links.txt").exists():
        pytest.skip("sample data not available in this environment")
    edges = pd.read_csv(directory / "edges.csv")
    links, info = to_string_format(edges, taxon=taxon, id_prefix=prefix)
    assert (directory / "string_links.txt").read_text() == links
    assert (directory / "string_protein_info.txt").read_text() == info
