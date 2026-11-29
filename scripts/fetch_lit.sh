#!/bin/bash
# Fetch the published grain-boundary energies the reproduction and domain gates read
# (Olmsted, Foiles & Holm, Acta Mater. 57, 3694 (2009), supplementary data 1 and 2).
set -euo pipefail
cd "$(dirname "$0")/../lit"
mkdir -p raw
get() {
  curl -sSL -A "Mozilla/5.0" -o "raw/$1" "https://ars.els-cdn.com/content/image/1-s2.0-S1359645409002274-$2"
  echo "$3  raw/$1" | sha256sum -c -
}
get olmsted2009_mmc1.txt mmc1.txt d58a081c238785623ae99c802768ceb433f6d903a6cb6cfe263234595a6d6707
get olmsted2009_mmc2.txt mmc2.txt 0ab3c7f869b89c3e5107d663ed1a6df3aef4b1e2ed234bd46d241ab20723e51f
