#!/bin/bash
# Digest of the solver stack the verifier imports: the python binary, shared libraries,
# the standard library and the four packages it uses. Bytecode caches are excluded
# because the verifier runs with a private pycache prefix and never reads them.
cd /opt/conda || exit 1
SP=lib/python3.12/site-packages
{
  find bin/python3.12 lib -maxdepth 1 -name '*.so*' -type f
  find bin/python3.12 -type f
  find lib/python3.12 -path "$SP" -prune -o -type f \( -name '*.py' -o -name '*.so' \) -print
  find $SP/lammps $SP/numpy $SP/scipy $SP/ase -type f \( -name '*.py' -o -name '*.so' -o -name '*.so.*' \)
  find $SP -maxdepth 1 -name '*.libs' -type d -exec find {} -type f \;
} 2>/dev/null | LC_ALL=C sort -u | tr '\n' '\0' | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
