import csv
import sys
import traceback
from collections import Counter
from itertools import combinations_with_replacement

from Bio import AlignIO
from Bio.Data.IUPACData import extended_protein_values

GAP = "-"
END_GAP = " "  # internal marker for a free end gap


def residue_score(a, b):
    """Chance that two residues match, interpreting ambiguity codes (B, Z, J, X)."""
    options_a = set(extended_protein_values.get(a, a))
    options_b = set(extended_protein_values.get(b, b))
    return len(options_a & options_b) / (len(options_a) * len(options_b))


def mark_end_gaps(seq):
    """Replace leading and trailing gaps with the free end gap marker."""
    left = len(seq) - len(seq.lstrip(GAP))
    core = seq.strip(GAP)
    right = len(seq) - left - len(core)
    return END_GAP * left + core + END_GAP * right


def alignment_stats(alignment, free_end_gaps=False):
    seqs = [str(record.seq).upper().replace(".", GAP) for record in alignment]
    lengths = [len(s) - s.count(GAP) for s in seqs]
    if free_end_gaps:
        seqs = [mark_end_gaps(s) for s in seqs]

    hits = 0.0
    pairs = 0
    identical = 0
    sites = 0

    for column in zip(*seqs):
        counts = Counter(column)
        del counts[END_GAP]
        # skip columns with fewer than 2 characters or only gaps
        if sum(counts.values()) < 2 or set(counts) == {GAP}:
            continue

        sites += 1
        if len(counts) == 1:  # one residue type, no internal gaps
            identical += 1

        for a, b in combinations_with_replacement(counts, 2):
            if a == GAP and b == GAP:
                continue
            n = counts[a] * (counts[a] - 1) // 2 if a == b else counts[a] * counts[b]
            pairs += n
            if GAP not in (a, b):
                hits += n * residue_score(a, b)

    return {
        "alignment_length": alignment.get_alignment_length(),
        "num_sequences": len(alignment),
        "pairwise_identity_percent": f"{100 * hits / pairs:.2f}" if pairs else "NA",
        "identical_sites_percent": f"{100 * identical / sites:.2f}" if sites else "NA",
        "max_sequence_length": max(lengths),
        "min_sequence_length": min(lengths),
    }


def main(alignment_path, csv_path, free_end_gaps):
    alignment = AlignIO.read(alignment_path, "fasta")
    stats = alignment_stats(alignment, free_end_gaps)
    with open(csv_path, "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=stats.keys())
        writer.writeheader()
        writer.writerow(stats)


if __name__ == "__main__":
    with open(snakemake.log[0], "w") as log:
        sys.stderr = log
        try:
            main(
                snakemake.input[0],
                snakemake.output[0],
                snakemake.params.free_end_gaps,
            )
        except Exception:
            traceback.print_exc()
            sys.exit(1)