import sys
import traceback

GAPS = ("-", ".")


def read_fasta(path):
    """Return (id, sequence) pairs. The id is the first word of the header."""
    records = []
    header = None
    parts = []
    with open(path) as handle:
        for line in handle:
            line = line.strip()
            if line.startswith(">"):
                if header is not None:
                    records.append((header, "".join(parts)))
                words = line[1:].split()
                header = words[0] if words else ""
                parts = []
            elif line:
                if header is None:
                    raise ValueError(f"{path} is not a valid FASTA file")
                parts.append(line)
    if header is not None:
        records.append((header, "".join(parts)))
    return records


def as_list(value):
    return [value] if isinstance(value, str) else list(value)


def main(sequence_path, pool_paths, output_path):
    merged = {}

    # Input proteins come first, so they win when an ID appears twice.
    for path in [sequence_path] + pool_paths:
        n_added = 0
        for seq_id, seq in read_fasta(path):
            seq = seq.upper()
            for gap in GAPS:
                seq = seq.replace(gap, "")
            if not seq_id or not seq:
                print(f"WARNING: skipping an empty record in {path}", file=sys.stderr)
            elif seq_id in merged:
                print(
                    f"WARNING: duplicate ID '{seq_id}' in {path} ignored",
                    file=sys.stderr,
                )
            else:
                merged[seq_id] = seq
                n_added += 1
        print(f"{path}: added {n_added} sequences", file=sys.stderr)

    with open(output_path, "w") as handle:
        for seq_id, seq in merged.items():
            handle.write(f">{seq_id}\n{seq}\n")


if __name__ == "__main__":
    with open(snakemake.log[0], "w") as log:
        sys.stderr = log
        try:
            main(
                snakemake.input.sequences,
                as_list(snakemake.input.pool),
                snakemake.output[0],
            )
        except Exception:
            traceback.print_exc()
            sys.exit(1)
