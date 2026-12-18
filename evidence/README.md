# p53–MDM2 public evidence notes

This directory contains abstract-level, publicly traceable p53–MDM2 evidence. It is a
curated bibliography with explicit verification limits, not a set of full-text-verified
facts.

## Mouse claim sources

The mouse claims in `claims/p53_mouse.json` were checked against records retrieved from
PubMed through the NCBI E-utilities `esearch` and `efetch` services on 2026-12-18. DOI,
author and bibliographic details were cross-checked with the Crossref works API. Only the
PubMed abstracts were read; publisher full texts were not used.

| PMID | DOI | Publication | Authors | Mouse claims |
| --- | --- | --- | --- | --- |
| [7477327](https://pubmed.ncbi.nlm.nih.gov/7477327/) | [10.1038/378206a0](https://doi.org/10.1038/378206a0) | Jones et al. Rescue of embryonic lethality in Mdm2-deficient mice by absence of p53. *Nature* 378(6553):206–208 (1995). | Stephen N. Jones; Amy E. Roe; Lawrence A. Donehower; Allan Bradley | CLM-0011–CLM-0012 |
| [9651526](https://pubmed.ncbi.nlm.nih.gov/9651526/) | [10.1016/s0925-4773(98)00074-4](https://doi.org/10.1016/s0925-4773(98)00074-4) | Léveillard et al. MDM2 expression during mouse embryogenesis and the requirement of p53. *Mechanisms of Development* 74(1–2):189–193 (1998). | Thierry Léveillard; Philippe Gorry; Karen Niederreither; Bohdan Wasylyk | CLM-0013–CLM-0015 |
| [22666487](https://pubmed.ncbi.nlm.nih.gov/22666487/) | [10.1371/journal.pone.0038212](https://doi.org/10.1371/journal.pone.0038212) | Clegg et al. Mdm2 RING mutation enhances p53 transcriptional activity and p53-p300 interaction. *PLoS ONE* 7(5):e38212 (2012). | Hilary V. Clegg; Yoko Itahana; Koji Itahana; Sundhar Ramalingam; Yanping Zhang | CLM-0016–CLM-0019 |

### Recording choices

- All nine mouse claims have species `Mus musculus`, source location `PubMed abstract`,
  and review status `pending_verification`. Their limitations state that only the abstract
  was read and identify what the abstract does not report. The ten pre-existing human
  claims also remain `pending_verification`.
- CLM-0012 records the Jones et al. result as genetic epistasis: Mdm2/p53 double-deficient
  mice develop normally and are viable, in contrast to the early developmental lethality of
  Mdm2-deficient mice. Its effect direction is `undetermined`; the record does not claim
  that p53 itself promotes or inhibits embryonic development. The authors' suggestion that
  Mdm2 acts in development by regulating p53 is identified as an interpretation in the
  record and its limitations.
- CLM-0014 and CLM-0015 record p53 independence of MDM2 and p21WAF1/CIP1 expression in
  mouse nasal respiratory epithelium as qualitative `no_change` observations. They do not
  assert exact quantitative equivalence or absence of p53 dependence in every tissue.
- Clegg et al.'s new results are described in the abstract as in vivo findings in the
  Mdm2(C462A) mouse model (CLM-0016–CLM-0018). The abstract attributes the MEF finding
  (CLM-0019) to a 2007 study and describes it as background; CLM-0019 explicitly records
  that it is secondary reporting within the 2012 abstract, not a new MEF experiment
  attributed to Clegg et al.

## Context bridges

`bridges/p53_context_bridges.json` contains four modelling assumptions. A bridge is not a
new biological fact, and a reviewed bridge does not change the review status of any claim.
Coverage below was checked against real pairs of public claims with
`EvidenceStore._bridge_covers`, and combination outcomes were checked with
`EvidenceStore.combine`.

| Bridge | Status | Declared context change | Public claim pairs covered | Effect of `combine` |
| --- | --- | --- | --- | --- |
| BRG-0001 | `reviewed` | Homo sapiens, Merkel cell carcinoma: cell lines → patient-derived xenograft | CLM-0008 ↔ CLM-0009/CLM-0010 (2 pairs) | Allows those two cross-model pairs via BRG-0001 |
| BRG-0002 | `reviewed` | Homo sapiens: cell culture → human tumour xenograft in nude mouse | CLM-0001/CLM-0002 ↔ CLM-0003/CLM-0004 (4 pairs) | Allows those four pairs via BRG-0002 |
| BRG-0003 | `reviewed` | Homo sapiens: human tumour xenograft in nude mouse → patient-derived xenograft | CLM-0003/CLM-0004 ↔ CLM-0009/CLM-0010 (4 pairs) | Allows those four pairs via BRG-0003 |
| BRG-0004 | `pending_review` | Homo sapiens Merkel cell carcinoma cell lines → Mus musculus wild-type/p53-null embryos | Would match CLM-0008 ↔ CLM-0014/CLM-0015 (2 pairs) only if approved | Licenses zero pairs: pending bridges are excluded before coverage is tested |

The reviewed bridges are deliberately narrow assumptions, not claims of model equivalence.
BRG-0003 in particular links a generic xenograft label to patient-derived xenografts without
claiming that the generic xenograft was patient-derived or that the tumour types and drugs
were the same. BRG-0004 is intentionally pending and is never used by the evidence store.
Each bridge lists limitations and only existing supporting claim IDs.

## Shipped case and store checks

`cases.json` was not changed. The shipped `p53-mdm2` case still includes only
`p53_human.json`: `load_case("p53-mdm2", Path("evidence"))` therefore returns 10 claims and
the three reviewed human bridges; BRG-0004 is omitted because its supporting mouse claims
are not part of that case. The full evidence directory loads 19 claims (10 human, 9 mouse)
and 4 bridges (3 reviewed, 1 pending_review).

Run the structural check from the public repository root:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m biolib.cli validate --evidence evidence
```

Structural validation is not full-text verification, and `reviewed` on a bridge records
acceptance of a scoped modelling assumption, not verification of the underlying abstracts
or claims.
