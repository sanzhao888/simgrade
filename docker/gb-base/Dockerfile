# Base image for the grain-boundary family: agent environment and verifier share it.
# Every package is pinned; rebuild produces the same solver stack.
FROM mambaorg/micromamba:2.3.3@sha256:800e7ade3ffe29c9a9ac2026163131495f8197c3852e572c5835beb4e8a33cd6
USER root
RUN micromamba install -y -n base -c conda-forge \
      python=3.12 \
      "lammps=2024.08.29=*nompi*" \
      numpy=1.26.4 scipy=1.14.1 ase=3.23.0 pymatgen=2024.8.9 \
      pyyaml=6.0.2 \
    && micromamba clean -a -y
ENV PATH=/opt/conda/bin:$PATH \
    OMP_NUM_THREADS=1
RUN python -c "import lammps, ase, numpy, scipy, pymatgen; l=lammps.lammps(cmdargs=[\"-log\",\"none\",\"-screen\",\"none\"]); print(l.version()); l.close()"
WORKDIR /app
