# Discoverability probe: original (efd18d7 + shape prune) vs fixed vectorized

Same capped spec, 600 s, one core each. Pass: vectorized reward >= original on every task. Result: 44/44.

| task | efd18d7 reward | t_best s | vectorized reward | t_best s | ok |
|---|---|---|---|---|---|
| twod-bp-gr-t00-n500 | 1.000 | 43.61 | 1.000 | 96.9 | yes |
| twod-bp-mos2-t00-n600 | 1.000 | 46.15 | 1.000 | 2.38 | yes |
| twod-gese-mos2-split-t15-n400 | 1.000 | 32.77 | 1.000 | 1.52 | yes |
| twod-gese-mos2-t15-e0.01 | 1.000 | 0.27 | 1.000 | 0.04 | yes |
| twod-gese-mos2-t22-e0.01 | 1.000 | 0.49 | 1.000 | 0.04 | yes |
| twod-hard-grap-phos-grap-t0-n6000 | 0.000 | 2657.31 | 1.000 | 398.22 | yes |
| twod-hard-hbn-mos2-phos-t10-n4000 | 0.196 | 554.98 | 1.000 | 285.03 | yes |
| twod-hard-sns-grap-hbn-t5-n4000 | 0.392 | 893.7 | 1.000 | 517.35 | yes |
| twod-hbn-gr-bp-n600 | 1.000 | 52.15 | 1.000 | 35.64 | yes |
| twod-hbn-graphene-split-t13.9-n150 | 1.000 | 30.29 | 1.000 | 1.78 | yes |
| twod-hbn-graphene-t10-e0.01 | 1.000 | 5.15 | 1.000 | 0.23 | yes |
| twod-hbn-graphene-t13.9-n150 | 1.000 | 34.94 | 1.000 | 1.75 | yes |
| twod-hbn-graphene-t22-e0.005 | 1.000 | 16.93 | 1.000 | 0.51 | yes |
| twod-hbn-graphene-t27-n150 | 1.000 | 21.02 | 1.000 | 0.89 | yes |
| twod-hbn-mos2-phos-n1500 | 1.000 | 359.02 | 1.000 | 413.43 | yes |
| twod-hbn-mos2-t13.9-n300 | 1.000 | 11.67 | 1.000 | 0.58 | yes |
| twod-hbn-mos2-t27-n300 | 1.000 | 13.9 | 1.000 | 0.69 | yes |
| twod-hbn-wse2-split-t10-n150 | 1.000 | 8.89 | 1.000 | 0.52 | yes |
| twod-hbn-wse2-t10-e0.01 | 1.000 | 1.82 | 1.000 | 0.14 | yes |
| twod-hbn-wse2-t10-n150 | 1.000 | 5.66 | 1.000 | 0.38 | yes |
| twod-hbn-wse2-t15-e0.01 | 1.000 | 0.18 | 1.000 | 0.05 | yes |
| twod-hbn-wse2-t17.5-n300 | 1.000 | 20.02 | 1.000 | 0.99 | yes |
| twod-mos2-graphene-t10-e0.01 | 1.000 | 3.57 | 1.000 | 0.22 | yes |
| twod-mos2-graphene-t15-e0.01 | 1.000 | 3.49 | 1.000 | 0.17 | yes |
| twod-mos2-graphene-t27-n300 | 1.000 | 94.4 | 1.000 | 4.28 | yes |
| twod-mos2-phos-mos2-e0.01 | 1.000 | 24.77 | 1.000 | 0.09 | yes |
| twod-mote2-graphene-t17.5-n150 | 1.000 | 23.59 | 1.000 | 1.13 | yes |
| twod-phos-grap-phos-e0.01 | 1.000 | 127.82 | 1.000 | 0.55 | yes |
| twod-phos-grap-phos-n1500 | 1.000 | 443.14 | 1.000 | 6.45 | yes |
| twod-phosphorene-graphene-t10-e0.01 | 1.000 | 6.69 | 1.000 | 0.24 | yes |
| twod-phosphorene-graphene-t5-e0.01 | 1.000 | 0.07 | 1.000 | 0.07 | yes |
| twod-phosphorene-hbn-split-t15-n400 | 1.000 | 65.38 | 1.000 | 3.11 | yes |
| twod-phosphorene-hbn-t15-e0.01 | 1.000 | 5.64 | 1.000 | 0.23 | yes |
| twod-phosphorene-hbn-t22-e0.01 | 1.000 | 3.07 | 1.000 | 0.2 | yes |
| twod-phosphorene-mos2-split-t0-n600 | 1.000 | 60.11 | 1.000 | 2.7 | yes |
| twod-phosphorene-mos2-t30-e0.005 | 1.000 | 1.38 | 1.000 | 0.08 | yes |
| twod-sns-graphene-split-t10-n400 | 1.000 | 64.02 | 1.000 | 2.45 | yes |
| twod-sns-graphene-t10-e0.01 | 1.000 | 0.04 | 1.000 | 0.03 | yes |
| twod-sns-graphene-t15-e0.01 | 1.000 | 6.2 | 1.000 | 0.28 | yes |
| twod-ws2-mose2-t17.5-n300 | 1.000 | 19.43 | 1.000 | 0.75 | yes |
| twod-ws2-mose2-t27-n300 | 1.000 | 32.14 | 1.000 | 1.48 | yes |
| twod-wse2-graphene-t15-e0.01 | 1.000 | 3.57 | 1.000 | 0.25 | yes |
| twod-wse2-mos2-t17.5-n300 | 1.000 | 21.88 | 1.000 | 1.44 | yes |
| twod-wse2-phos-mos2-n1500 | 0.900 | 394.75 | 1.000 | 113.57 | yes |
