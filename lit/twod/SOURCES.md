# Sources for the 2D supercell family (fetched 2026-10-13)

Papers are not redistributed. Below are citations and the table values the reproduction gate
(`scibench/twod/repro.py`) compares against, transcribed from the arXiv versions.

## Lopes dos Santos, Peres, Castro Neto, PRB 86, 155449 (2012)
https://arxiv.org/abs/1202.1088 (read via ar5iv). Eq. 5: cos θ(m,r) = (3m²+3mr+r²/2)/(3m²+3mr+r²), m, r coprime, all commensurate angles 0<θ<π/3. Superlattice basis rows [[m, m+r],[-(m+r), 2m+r]] (gcd(r,3)=1) and [[m+r/3, r/3],[-r/3, m+2r/3]] (gcd(r,3)=3) on a1 = a(1/2,√3/2), a2 = a(-1/2,√3/2).

## Cisternas & Correa, arXiv:1202.2612
https://arxiv.org/abs/1202.2612, Table 1 (m, n, N, θ, D in nm):
```
2 1 28 21.8◦ 0.65
3 2 76 13.2◦ 1.05
4 3 148 9.4◦ 1.50
5 4 244 7.3◦ 1.91
6 5 364 6.0◦ 2.30
```

## Cantele et al., PRR 2, 043127 (2020), arXiv:2004.14323
https://arxiv.org/abs/2004.14323. Twist angles 1.08°, 1.61°, 2.65°, 3.698°; indices (31,30), (21,20), (13,12), (9,8); supercells of 11164, 5044, 1876, 868 atoms; lattice parameters 129.75, 87.21, 53.19, 36.18 Å.

## Naimer, Zollner, Gmitra, Fabian, PRB 104, 195156 (2021), arXiv:2108.06126
https://arxiv.org/abs/2108.06126, Table I (|Θ| in °, (n,m), (n',m'), strain in % for MoS2, WS2, MoSe2, WSe2, atoms) and Table II lattice constants (Å): graphene 2.46, MoS2 3.185, WS2 3.18, MoSe2 3.319, WSe2 3.319.
```
0.0 (4,0) (3,0) -2.9 -3.05 1.19 1.19 59
0.0 (0,5) (0,4) 3.58 3.41 7.93 7.93 98
5.2 (3,1) (2,1) -4.99 -5.14 -1.0 -1.0 47
6.6 (3,2) (2,2) 2.89 2.73 7.22 7.22 74
9.5 (3,2) (3,1) 7.1 6.93 11.6 11.6 77
10.9 (2,1) (1,1) -15.24 -15.37 -11.67 -11.67 23
13.9 (3,1) (3,0) 7.73 7.56 12.26 12.26 53
13.9 (0,4) (1,3) 16.7 16.52 21.61 21.61 71
13.9 (5,0) (3,1) -6.64 -6.78 -2.71 -2.71 89
19.1 (2,1) (2,0) -2.13 -2.28 1.99 1.99 26
22.7 (3,2) (1,3) 7.1 6.93 11.6 11.6 77
23.4 (3,2) (3,0) -10.89 -11.03 -7.14 -7.14 65
27.0 (3,1) (1,2) -4.99 -5.14 -1.0 -1.0 47
30.0 (2,0) (1,1) 12.13 11.95 16.84 16.84 17
30.0 (5,0) (2,2) -10.3 -10.44 -6.53 -6.53 86
```

## Necio & Birowska, arXiv:2008.00852 (supercell-core)
https://arxiv.org/abs/2008.00852, Table I (twist angle in °, substrate matrix M, top-layer matrix N, atoms). Each matrix is printed over two lines in the paper; rows are given here as [[m11, m12], [m21, m22]].
```
1.1  M=[[30, 60], [-60, -29]]  N=[[29, 60], [-60, -30]]  atoms=10920
2.0  M=[[50, 33], [-49, -16]]  N=[[49, 33], [-50, -17]]  atoms=3268
3.9  M=[[9, 17], [-17, -8]]  N=[[8, 17], [-17, -9]]  atoms=868
6.0  M=[[12, 37], [21, 57]]  N=[[21, 62], [12, 31]]  atoms=364
17.9  M=[[12, 37], [21, 57]]  N=[[21, 62], [12, 31]]  atoms=372
21.8  M=[[59, 55], [13, 12]]  N=[[73, 68], [-16, -15]]  atoms=28
27.8  M=[[9, 11], [42, 47]]  N=[[33, 38], [21, 23]]  atoms=156
29.4  M=[[19, 49], [-14, -31]]  N=[[14, 39], [-19, -46]]  atoms=388
```

## Lattice constants
Crystallography Open Database query results for each composition are in cod/ (CSV, one row per entry, with the cited refinement). The values used and the entry IDs are in scibench/twod/materials.py.
