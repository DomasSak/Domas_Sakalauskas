# phylogenetic QC pipeline
current version can take your protein sequences in *.fasta format and produce:
- combined file (if the sequences were in separate files)
- alignment (using mafft)
- alignment statistics
- phylogenetic tree (using IQ-TREE2)\
- json files with/without custom msa for AlphaFold3 web
	- if you have a sequence set that you want to use as msa, place all the sequences in one *.fasta file and in data/af3_msa
	- if you dont have sequence set that you want to use as custom msa, the msa can be create from all the amino acid sequences placed in input
- pick the best structure replicate produced by AlphaFold3 

input:
- if you have separate *.fasta files place them in: data/aa_sep
- if you have one *.fasta file with multiple protein sequences place them in: data/aa_cat
- folded AlphaFold3 structures should be manually placed in data/structures/<set_name>/<folders_with_different_proteins>

Github repository was structured based on Miglės BacPhylo and <a href="https://slides.com/johanneskoester/snakemake-tutorial#/60" > Snakemakes provided slides </a>
