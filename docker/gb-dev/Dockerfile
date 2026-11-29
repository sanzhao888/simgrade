# Dev image: base + pytest, for the repo test suite and the reference searches.
FROM scibench/gb-base:0.1
RUN micromamba install -y -n base -c conda-forge pytest=8.3.3 && micromamba clean -a -y
