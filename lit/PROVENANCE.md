# Literature data used by the reproduction gate

| file | what | source | licence / terms | sha256 |
|---|---|---|---|---|
| raw/olmsted2009_mmc1.txt | GB energies (J/m^2) of 388 boundaries, Ni (Foiles-Hoyt EAM) and Al (Ercolessi-Adams EAM) | D. L. Olmsted, S. M. Foiles, E. A. Holm, Acta Mater. 57, 3694 (2009), supplementary data 1, https://ars.els-cdn.com/content/image/1-s2.0-S1359645409002274-mmc1.txt, fetched 2026-10-13 | journal supplementary material; used as reference data with citation | d58a081c238785623ae99c802768ceb433f6d903a6cb6cfe263234595a6d6707 |
| raw/olmsted2009_mmc2.txt | grain orientation matrices for the same 388 boundaries | same paper, supplementary data 2 (-mmc2.txt) | as above | 0ab3c7f869b89c3e5107d663ed1a6df3aef4b1e2ed234bd46d241ab20723e51f |
| raw/erickson_homer_v1.csv, raw/priedeman_homer_v1.csv | Ni [100]-axis GB energies (Foiles-Hoyt), with Olmsted values where they overlap | Erickson & Homer, Scripta Mater. (2020); Priedeman et al., Acta Mater. 161, 431 (2018); Mendeley Data bz46sgxm8g v1 | CC BY 4.0 | 38fb3c97...f4235e / 0510188d...ad64be |

Not used, and why: the Tschopp/Coleman/McDowell Cu-Al tilt dataset (NIST MDR 11256/358) is offline
(the repository returns 404; the Wayback Machine has the landing page but not the files), and
Holm et al., Scripta Mater. 63, 905 (2010) (Al, Au, Cu, Ni) has no supplementary file we could
reach. There is no accessible tabulated survey for a Cu potential, so Cu is out of the family.

## Anchor status under the read-the-source rule (lead, 2026-10-16)

- Olmsted 2009 energies (mmc1) and orientations (mmc2): the numbers are read directly from the
  authors' supplementary data files. They gate (reproduction gate, domain lit_check). Verified.
- Which potential each mmc1 column used (Ni: Foiles-Hoyt 2006 EAM; Al: Ercolessi-Adams 1994 EAM)
  and how the boundaries were relaxed: inferred, corroborated by our reproduction (23/24 Al,
  22/24 Ni, median +0.25%/+0.04%; reports/gb-validation.md). This is a method claim from the paper
  body, which we have not read: Acta Mater. 57, 3694 is closed access. Searched 2026-10-16: OSTI
  (no record of this paper or a Sandia report version), OpenAlex (oa_status closed, no repository
  copy), INIS (402), web search (publisher page and ResearchGate only). Upgrade to verified only
  after reading the methods section.
- Erickson-Homer and Priedeman-Homer CSVs: not read by any code, gate nothing. Their Olmsted
  columns are citations of other work and must not be used as anchors.
