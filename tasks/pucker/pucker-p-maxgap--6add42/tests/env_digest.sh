#!/bin/bash
# Digest of the solver stack the verifier runs: python, its standard library, the packages it
# imports (numpy, scipy, ase, spglib), Quantum ESPRESSO's pw.x and pp.x, the MPI launcher and
# every shared library in /opt/conda/lib. Bytecode caches are excluded (private pycache prefix).
cd /opt/conda || exit 1
SP=lib/python3.12/site-packages
{
  find bin/python3.12 bin/pw.x bin/pp.x bin/mpirun bin/mpiexec bin/prterun -type f
  find lib -maxdepth 1 -name '*.so*' -type f
  find lib/openmpi lib/pmix lib/prte -type f 2>/dev/null
  find lib/python3.12 -path "$SP" -prune -o -type f \( -name '*.py' -o -name '*.so' \) -print
  find $SP/numpy $SP/scipy $SP/ase $SP/spglib -type f \( -name '*.py' -o -name '*.so' -o -name '*.so.*' \)
  find $SP -maxdepth 1 -name '*.libs' -type d -exec find {} -type f \;
} 2>/dev/null | LC_ALL=C sort -u | tr '\n' '\0' | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
