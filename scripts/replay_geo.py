"""Recompute the held-out CDKN1A readout from pinned GEO and Ensembl inputs."""
import csv
import gzip
import hashlib
import json
import math
import re
import statistics
import sys
import tarfile
import urllib.request
from pathlib import Path

GEO = "https://ftp.ncbi.nlm.nih.gov/geo/series/GSE211nnn/GSE211244/suppl/"
GTF = "https://ftp.ensembl.org/pub/release-104/gtf/homo_sapiens/Homo_sapiens.GRCh38.104.gtf.gz"
DE = "GSE211244_deseq2_DMSO_vs_Nutlin_HCT116"
FILES = {
    "ref.gz": "2c1be3a18925eb033052f4019512eab4cb3227b2a87e7766787452fa6ebbb79c",
    "GSE211244_RAW.tar": "676294980f4abd17a5ca393dbbf1459e781bab5c4b61662e41feeed9af5f0a3e",
    DE+".tsv.gz": "51e407697061aa019be7b58be027189577ca947d072b43710fa644898c4fcfa1",
    DE+"_p53KO.tsv.gz": "eec3403a2137cb5cbd5a3df18c0968146812735df85d5f97ea10c7c54b4d766c",
}
GENE = "ENSG00000124762"


def replay(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        path = cache / name
        if not path.exists():
            urllib.request.urlretrieve(GTF if name == "ref.gz" else GEO + name, path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected file digest: " + name)
    with gzip.open(cache / "ref.gz", "rt") as stream:
        ids = {re.search(r'transcript_id "(ENST\d+)"', s)[1] for s in stream
               if GENE in s and "\ttranscript\t" in s and 'gene_name "CDKN1A"' in s}
    if not ids:
        raise ValueError("Missing transcript mapping")
    result = {"series": "GSE211244", "gene": GENE, "transcripts": sorted(ids), "files": FILES}
    with tarfile.open(cache / "GSE211244_RAW.tar") as tar:
        for genotype, suffix in (("wt", ""), ("pko", "_p53KO")):
            with gzip.open(cache / (DE + suffix + ".tsv.gz"), "rt") as stream:
                entry, = [r for r in csv.DictReader(stream, delimiter="\t")
                          if r["gene"] == GENE and r["hgnc_symbol"] == "CDKN1A"]
            row = result[genotype] = {"log2FC": float(entry["log2FoldChange"]), "padj": float(entry["padj"])}
            for group in ("dmso", "nut"):
                samples = row[group] = {}
                for member in tar:
                    match = re.fullmatch(r"(GSM\d+)_" + genotype + "_" + group + r"_\d+\.tsv\.gz", member.name)
                    if not match:
                        continue
                    with gzip.open(tar.extractfile(member), "rt") as stream:
                        if stream.readline().strip().split("\t")[-1] != "tpm":
                            raise ValueError("Expected TPM")
                        values = [float(s.split("\t")[-1]) for s in stream if s.split(".", 1)[0] in ids]
                    if not values or match[1] in samples:
                        raise ValueError("Missing mapping or duplicated sample")
                    samples[match[1]] = round(sum(values), 5)
                if len(samples) != 3:
                    raise ValueError("Unexpected sample set")
            row["log2TPM"] = math.log2(statistics.mean(row["nut"].values()) / statistics.mean(row["dmso"].values()))
    return result


if __name__ == "__main__":
    result = replay(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result)
