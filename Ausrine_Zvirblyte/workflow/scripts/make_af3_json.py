import json
import re
import sys
import traceback
from pathlib import Path

GAP = "-"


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


def read_alignment(path):
    alignment = {}
    for seq_id, row in read_fasta(path):
        if seq_id in alignment:
            raise ValueError(f"Duplicate ID '{seq_id}' in alignment {path}")
        alignment[seq_id] = row.upper().replace(".", GAP)
    lengths = {len(row) for row in alignment.values()}
    if len(lengths) > 1:
        raise ValueError(f"{path} is not an alignment: sequences differ in length")
    return alignment


def alignment_to_a3m(query_id, query_seq, alignment):
    """Re-express an alignment as A3M with `query_id` as the query.

    Columns where the query has a gap are removed from the query. Residues of
    other sequences in those columns become lowercase insertions.
    """
    if query_id not in alignment:
        raise ValueError(f"'{query_id}' was not found in the alignment")
    query_row = alignment[query_id]
    if query_row.replace(GAP, "") != query_seq:
        raise ValueError(f"The sequence of '{query_id}' differs between files")

    lines = [">query", query_seq]
    n_rows = 0
    for seq_id, row in alignment.items():
        if seq_id == query_id:
            continue
        converted = []
        has_match = False
        for q_char, char in zip(query_row, row):
            if q_char != GAP:
                converted.append(char)
                has_match = has_match or char != GAP
            elif char != GAP:
                converted.append(char.lower())
        if not has_match:  # shares no column with the query
            continue
        n_rows += 1
        lines += [f">seq_{n_rows}", "".join(converted)]
    return "\n".join(lines) + "\n", n_rows


def make_job(name, sequence, model_seeds, copies, msa):
    chain = {"sequence": sequence, "count": copies}
    if msa is not None:
        chain["unpairedMsa"] = msa
    return {
        "name": name,
        "modelSeeds": [str(seed) for seed in model_seeds],
        "sequences": [{"proteinChain": chain}],
        "dialect": "alphafoldserver",
        "version": 1,
    }


def unique_name(seq_id, used):
    #base = seq_id.split("|")[0]
    base = seq_id.split("|")[0].split(".")[0]
    name = base
    i = 1
    while name in used:
        i += 1
        name = f"{base}_{i}"
    if name != base:
        print(
            f"WARNING: job name '{base}' is used more than once; using '{name}'",
            file=sys.stderr,
        )
    used.add(name)
    return name


def write_json(path, jobs):
    with open(path, "w") as handle:
        json.dump(jobs, handle, indent=2)
        handle.write("\n")


def main(sequence_path, msa_path, output_dir, model_seeds, copies, one_file, max_jobs):
    if not model_seeds:
        raise ValueError("model_seeds must contain at least one seed")
    if int(copies) < 1:
        raise ValueError("copies must be at least 1")

    records = read_fasta(sequence_path)
    if not records:
        raise ValueError(f"No sequences found in {sequence_path}")
    alignment = read_alignment(msa_path) if msa_path else None

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    jobs = []
    seen_ids = set()
    used_names = set()
    for seq_id, sequence in records:
        if seq_id in seen_ids:
            raise ValueError(f"Duplicate sequence ID '{seq_id}' in {sequence_path}")
        seen_ids.add(seq_id)
        sequence = sequence.upper()

        msa = None
        if alignment is not None:
            msa, n_rows = alignment_to_a3m(seq_id, sequence, alignment)
            if n_rows == 0:
                print(f"WARNING: '{seq_id}' has no other sequences in its MSA",
                      file=sys.stderr)
            else:
                print(f"{seq_id}: MSA with {n_rows} sequences", file=sys.stderr)

        name = unique_name(seq_id, used_names)
        jobs.append((name, make_job(name, sequence, model_seeds, int(copies), msa)))

    if one_file:
        for name, job in jobs:
            safe = re.sub(r"[^\w.\-]", "_", name)
            write_json(out / f"{safe}.json", [job])
        n_files = len(jobs)
    else:
        only_jobs = [job for _, job in jobs]
        chunks = [only_jobs[i:i + max_jobs] for i in range(0, len(only_jobs), max_jobs)]
        for number, chunk in enumerate(chunks, start=1):
            write_json(out / f"af3_jobs_{number:03d}.json", chunk)
        n_files = len(chunks)
    print(f"Wrote {len(jobs)} jobs in {n_files} file(s)", file=sys.stderr)


if __name__ == "__main__":
    with open(snakemake.log[0], "w") as log:
        sys.stderr = log
        try:
            msa = snakemake.input.msa
            main(
                snakemake.input.sequences,
                msa if (msa and snakemake.params.custom_msa) else None,
                snakemake.output[0],
                snakemake.params.model_seeds,
                snakemake.params.copies,
                snakemake.params.one_file_per_sequence,
                snakemake.params.max_jobs_per_file,
            )
        except Exception:
            traceback.print_exc()
            sys.exit(1)
