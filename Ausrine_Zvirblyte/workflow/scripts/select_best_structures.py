import re
import shutil
import sys
import traceback
from pathlib import Path

from Bio.PDB.MMCIF2Dict import MMCIF2Dict


def as_list(value):
    return [value] if isinstance(value, str) else list(value)


def mean_ca_plddt(path):
    """Mean pLDDT of the protein C-alpha atoms (AlphaFold 3 stores pLDDT as B-factor)."""
    cif = MMCIF2Dict(str(path))
    groups = as_list(cif["_atom_site.group_PDB"])
    atoms = as_list(cif["_atom_site.label_atom_id"])
    plddts = as_list(cif["_atom_site.B_iso_or_equiv"])

    # group "ATOM" excludes ligands and ions, e.g. a calcium ion is also called "CA"
    values = [
        float(plddt)
        for group, atom, plddt in zip(groups, atoms, plddts)
        if group == "ATOM" and atom == "CA"
    ]
    if not values:
        raise ValueError(f"No C-alpha atoms found in {path}")
    return sum(values) / len(values)


def model_number(path):
    match = re.search(r"_model_(\d+)", path.name)
    return int(match.group(1)) if match else 0


def main(cif_paths, set_dir, best_dir, plddt_file):
    set_dir = Path(set_dir)
    best_dir = Path(best_dir)

    replicates = {}
    for path in map(Path, cif_paths):
        replicates.setdefault(path.parent.name, []).append(path)

    # every protein folder needs at least one replicate
    for folder in sorted(p for p in set_dir.iterdir() if p.is_dir()):
        if folder.name not in replicates:
            raise ValueError(f"No .cif files found in {folder}")

    best_dir.mkdir(parents=True, exist_ok=True)
    lines = []
    for protein in sorted(replicates):
        scores = {}
        for path in sorted(replicates[protein], key=model_number):
            scores[path] = mean_ca_plddt(path)
            print(f"{protein}\t{path.name}\t{scores[path]:.2f}", file=sys.stderr)

        # max() keeps the first of equal scores, i.e. the lowest model number
        best = max(scores, key=scores.get)
        target = best_dir / best.name
        if target.exists():
            raise ValueError(f"{target} already exists: duplicate file names")
        shutil.copy2(best, target)
        print(f"{protein}: best is {best.name}", file=sys.stderr)
        lines.append(f"{protein}\t{scores[best]:.2f}\n")

    with open(plddt_file, "w") as handle:
        handle.writelines(lines)


if __name__ == "__main__":
    with open(snakemake.log[0], "w") as log:
        sys.stderr = log
        try:
            main(
                list(snakemake.input),
                snakemake.params.set_dir,
                snakemake.output.best_dir,
                snakemake.output.plddt,
            )
        except Exception:
            traceback.print_exc()
            sys.exit(1)
