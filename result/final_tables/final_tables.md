# Final tables

## Definitions and data

**Data.** One result file per run is read from `result/<group>/` (`optimal_*`, `fm0_*`, `fm1_*`, `fm2_*`; iteration files skipped) for the groups exp_base, exp_cost, exp_gamma, exp_scale, exp_lowprem: 4,200 runs. The group exp_det is not used. T7 and T8 read `<group>/evaluation.csv`.

**Corrections.** Rerun (3 runs): exp_cost/optimal_base_seed3_Mixed_gamma10_tcs_1.5, exp_cost/optimal_base_seed6_Mixed_gamma10_tcs_2, exp_gamma/fm1_s2b_seed3_HD_gamma30. In each, one master solve returned as "optimal" a value below the master value of a later iteration (which has more scenarios and cannot be higher), so the recorded UB was wrong. The runs were solved again on another computer and replace the original rows. Evidence: `result/audit/rerun/`, `audit/C1_violations.csv`, `audit/C6_rerun_summary.csv`.

LB recalculation (13 runs; exp_gamma 12, exp_scale 1): runs whose last subproblem stopped at its time limit, so the recorded LB came from the solver bound. The worst-case profit of the stored design was computed again; LB = max(LB, that value). The other 17 such runs reached the time limit of the recalculation and keep their LB. Evidence: `result/audit/E_lb_recalc.csv` (Status ok), `audit/lb_recalc/`.

**Definitions.** TOL = 0.002. Gap_pct = 100 (UB - LB) / |UB|. A run is Proven if UB - LB <= TOL |UB|. An instance is one (group, instance set, seed, DI scenario, Gamma, TC_Scale, TC_Ref) with the four policies optimal, fm0, fm1, fm2 (exp_scale: optimal only).
- Best_Uniform: the uniform policy with the largest LB (ties: fm0, then fm1, then fm2); Fm_Best_LB is its LB, Fm_Best_UB = max over the uniform policies of max(UB, LB).
- Opt_LB = max(LB_optimal, Fm_Best_LB): every uniform design is feasible for the optimal policy, so the optimal value cannot be below Fm_Best_LB. Opt_UB = max(UB_optimal, Opt_LB). Floor_Applied marks the instances where LB_optimal < Fm_Best_LB.
- VoD = Opt_LB - Fm_Best_LB; VoD_Low = max(0, Opt_LB - Fm_Best_UB); VoD_High = Opt_UB - Fm_Best_LB. The interval [VoD_Low, VoD_High] holds whether or not the runs are proven. Percentages are relative to Fm_Best_LB; Gain_fmX_pct = 100 (Opt_LB - LB_fmX) / LB_fmX.
- Positive_Certain: VoD_Low > 0. Positive_Point: VoD_pct > 0.2. All_Proven: all policies of the instance are Proven. Columns starting with AP_ use All_Proven instances only.

Two decimals; money values as integers.

## T1 Base experiment (exp_base), by DI

Scope: Means, medians, maxima and counts over all 50 instances of a row; AP_ columns over the All_Proven instances of the row only.

| DI_Scenario | N | All_Proven | Mean_Opt_LB | Mean_LB_fm0 | Mean_LB_fm1 | Mean_LB_fm2 | Mean_VoD | Mean_VoD_pct | Median_VoD_pct | Max_VoD_pct | AP_Mean_VoD | AP_Mean_VoD_pct | AP_Median_VoD_pct | AP_Max_VoD_pct | Mean_VoD_Low_pct | Mean_VoD_High_pct | Positive_Certain | Positive_Point | Best_fm0 | Best_fm1 | Best_fm2 | Mean_Share_Mode0 | Mean_Share_Mode1 | Mean_Share_Mode2 | Mean_Gain_fm0_pct | Mean_Gain_fm1_pct | Mean_Gain_fm2_pct | Floor_Applied | Max_Floor_Amount | Max_Floor_Amount_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HD | 50 | 46 | 83,146 | 67,954 | 78,919 | 79,160 | 1,623 | 2.07 | 2.27 | 4.44 | 1,725 | 2.19 | 2.33 | 4.44 | 2.01 | 2.21 | 44 | 41 | 0 | 27 | 23 | 0.00 | 0.46 | 0.53 | 22.19 | 5.30 | 5.55 | 2 | 2,873 | 3.21 |
| MD | 50 | 48 | 72,574 | 67,954 | 69,754 | 63,922 | 1,612 | 2.36 | 1.86 | 7.52 | 1,600 | 2.32 | 1.86 | 7.52 | 2.30 | 2.48 | 47 | 46 | 16 | 27 | 7 | 0.34 | 0.47 | 0.19 | 6.82 | 4.25 | 14.90 | 1 | 1,610 | 1.91 |
| Mixed | 50 | 45 | 73,242 | 67,954 | 69,930 | 64,480 | 2,085 | 2.98 | 2.85 | 6.86 | 2,184 | 3.10 | 2.98 | 6.86 | 2.93 | 3.10 | 49 | 48 | 13 | 30 | 7 | 0.40 | 0.41 | 0.19 | 7.76 | 4.91 | 14.91 | 1 | 2,788 | 3.37 |
| LD | 50 | 50 | 68,369 | 67,954 | 62,554 | 50,153 | 372 | 0.55 | 0.22 | 2.96 | 372 | 0.55 | 0.22 | 2.96 | 0.53 | 0.57 | 41 | 25 | 48 | 2 | 0 | 0.83 | 0.15 | 0.02 | 0.61 | 9.55 | 38.38 | 1 | 3 | 0.00 |

## T2 Delivery cost level (TC_Scale 1.0 = exp_base, others = exp_cost)

Scope: Means, medians, maxima and counts over all 50 instances of a row; AP_ columns over the All_Proven instances of the row only.

| TC_Scale | DI_Scenario | N | All_Proven | Mean_Opt_LB | Mean_LB_fm0 | Mean_LB_fm1 | Mean_LB_fm2 | Mean_VoD | Mean_VoD_pct | Median_VoD_pct | Max_VoD_pct | AP_Mean_VoD | AP_Mean_VoD_pct | AP_Median_VoD_pct | AP_Max_VoD_pct | Mean_VoD_Low_pct | Mean_VoD_High_pct | Positive_Certain | Positive_Point | Best_fm0 | Best_fm1 | Best_fm2 | Mean_Share_Mode0 | Mean_Share_Mode1 | Mean_Share_Mode2 | Mean_Gain_fm0_pct | Mean_Gain_fm1_pct | Mean_Gain_fm2_pct | Floor_Applied | Max_Floor_Amount | Max_Floor_Amount_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0.50 | HD | 50 | 41 | 96,348 | 71,195 | 86,423 | 96,120 | 227 | 0.27 | 0.00 | 3.10 | 205 | 0.25 | 0.00 | 3.10 | 0.24 | 0.43 | 15 | 12 | 0 | 0 | 50 | 0.00 | 0.07 | 0.93 | 35.17 | 11.39 | 0.27 | 7 | 1,578 | 1.69 |
| 0.50 | MD | 50 | 44 | 80,440 | 71,195 | 76,812 | 78,619 | 1,112 | 1.48 | 1.07 | 5.70 | 1,136 | 1.53 | 1.15 | 5.70 | 1.40 | 1.64 | 40 | 36 | 1 | 11 | 38 | 0.11 | 0.33 | 0.56 | 12.98 | 4.75 | 2.62 | 4 | 2,449 | 2.67 |
| 0.50 | Mixed | 50 | 41 | 81,287 | 71,195 | 76,989 | 79,256 | 1,410 | 1.83 | 1.47 | 6.59 | 1,418 | 1.84 | 1.49 | 6.59 | 1.70 | 1.99 | 46 | 45 | 2 | 6 | 42 | 0.18 | 0.28 | 0.54 | 14.11 | 5.58 | 2.85 | 4 | 1,345 | 1.49 |
| 0.50 | LD | 50 | 50 | 72,395 | 71,195 | 70,056 | 63,570 | 691 | 0.96 | 0.58 | 4.94 | 691 | 0.96 | 0.58 | 4.94 | 0.95 | 0.98 | 46 | 38 | 33 | 16 | 1 | 0.58 | 0.34 | 0.08 | 1.70 | 3.40 | 14.31 | 0 | 0 | 0.00 |
| 1.00 | HD | 50 | 46 | 83,146 | 67,954 | 78,919 | 79,160 | 1,623 | 2.07 | 2.27 | 4.44 | 1,725 | 2.19 | 2.33 | 4.44 | 2.01 | 2.21 | 44 | 41 | 0 | 27 | 23 | 0.00 | 0.46 | 0.53 | 22.19 | 5.30 | 5.55 | 2 | 2,873 | 3.21 |
| 1.00 | MD | 50 | 48 | 72,574 | 67,954 | 69,754 | 63,922 | 1,612 | 2.36 | 1.86 | 7.52 | 1,600 | 2.32 | 1.86 | 7.52 | 2.30 | 2.48 | 47 | 46 | 16 | 27 | 7 | 0.34 | 0.47 | 0.19 | 6.82 | 4.25 | 14.90 | 1 | 1,610 | 1.91 |
| 1.00 | Mixed | 50 | 45 | 73,242 | 67,954 | 69,930 | 64,480 | 2,085 | 2.98 | 2.85 | 6.86 | 2,184 | 3.10 | 2.98 | 6.86 | 2.93 | 3.10 | 49 | 48 | 13 | 30 | 7 | 0.40 | 0.41 | 0.19 | 7.76 | 4.91 | 14.91 | 1 | 2,788 | 3.37 |
| 1.00 | LD | 50 | 50 | 68,369 | 67,954 | 62,554 | 50,153 | 372 | 0.55 | 0.22 | 2.96 | 372 | 0.55 | 0.22 | 2.96 | 0.53 | 0.57 | 41 | 25 | 48 | 2 | 0 | 0.83 | 0.15 | 0.02 | 0.61 | 9.55 | 38.38 | 1 | 3 | 0.00 |
| 1.50 | HD | 50 | 48 | 74,344 | 64,771 | 71,672 | 62,594 | 1,467 | 2.05 | 1.92 | 4.93 | 1,459 | 2.05 | 1.92 | 4.93 | 2.00 | 2.16 | 49 | 47 | 3 | 38 | 9 | 0.18 | 0.54 | 0.28 | 14.67 | 3.82 | 21.46 | 1 | 327 | 0.40 |
| 1.50 | MD | 50 | 49 | 67,429 | 64,771 | 63,027 | 49,509 | 1,613 | 2.46 | 2.25 | 7.89 | 1,640 | 2.50 | 2.43 | 7.89 | 2.41 | 2.56 | 48 | 48 | 33 | 16 | 1 | 0.58 | 0.34 | 0.09 | 4.12 | 7.46 | 41.22 | 0 | 0 | 0.00 |
| 1.50 | Mixed | 50 | 49 | 67,930 | 64,771 | 63,186 | 49,977 | 2,108 | 3.20 | 2.91 | 11.50 | 2,128 | 3.23 | 3.02 | 11.50 | 3.15 | 3.31 | 48 | 48 | 31 | 18 | 1 | 0.62 | 0.29 | 0.09 | 4.88 | 7.97 | 40.81 | 0 | 0 | 0.00 |
| 1.50 | LD | 50 | 50 | 64,967 | 64,771 | 55,717 | 37,603 | 196 | 0.30 | 0.12 | 1.93 | 196 | 0.30 | 0.12 | 1.93 | 0.29 | 0.34 | 31 | 20 | 50 | 0 | 0 | 0.92 | 0.07 | 0.01 | 0.30 | 17.22 | 81.40 | 1 | 2 | 0.00 |
| 2.00 | HD | 50 | 50 | 67,833 | 61,621 | 64,699 | 46,649 | 1,829 | 2.84 | 1.82 | 12.34 | 1,829 | 2.84 | 1.82 | 12.34 | 2.79 | 2.91 | 50 | 49 | 13 | 31 | 6 | 0.32 | 0.53 | 0.16 | 10.05 | 5.32 | 57.96 | 0 | 0 | 0.00 |
| 2.00 | MD | 50 | 50 | 63,252 | 61,621 | 56,554 | 35,605 | 1,135 | 1.83 | 1.50 | 6.31 | 1,135 | 1.83 | 1.50 | 6.31 | 1.78 | 1.92 | 45 | 43 | 41 | 9 | 0 | 0.71 | 0.24 | 0.04 | 2.66 | 12.83 | 102.47 | 1 | 62 | 0.09 |
| 2.00 | Mixed | 50 | 50 | 63,694 | 61,621 | 56,698 | 35,948 | 1,692 | 2.73 | 2.52 | 7.42 | 1,692 | 2.73 | 2.52 | 7.42 | 2.67 | 2.80 | 46 | 46 | 40 | 10 | 0 | 0.72 | 0.22 | 0.06 | 3.37 | 13.31 | 101.28 | 0 | 0 | 0.00 |
| 2.00 | LD | 50 | 50 | 61,728 | 61,621 | 49,343 | 25,486 | 107 | 0.17 | 0.04 | 1.26 | 107 | 0.17 | 0.04 | 1.26 | 0.14 | 0.24 | 26 | 15 | 50 | 0 | 0 | 0.95 | 0.04 | 0.01 | 0.17 | 26.37 | 203.64 | 1 | 43 | 0.08 |

## T3 Budget Gamma (exp_gamma, instance s2b)

Scope: Means, medians, maxima and counts over all 10 instances of a row; AP_ columns over the All_Proven instances of the row only.

| Gamma | DI_Scenario | N | All_Proven | Mean_Opt_LB | Mean_LB_fm0 | Mean_LB_fm1 | Mean_LB_fm2 | Mean_VoD | Mean_VoD_pct | Median_VoD_pct | Max_VoD_pct | AP_Mean_VoD | AP_Mean_VoD_pct | AP_Median_VoD_pct | AP_Max_VoD_pct | Mean_VoD_Low_pct | Mean_VoD_High_pct | Positive_Certain | Positive_Point | Best_fm0 | Best_fm1 | Best_fm2 | Mean_Share_Mode0 | Mean_Share_Mode1 | Mean_Share_Mode2 | Mean_Gain_fm0_pct | Mean_Gain_fm1_pct | Mean_Gain_fm2_pct | Floor_Applied | Max_Floor_Amount | Max_Floor_Amount_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 15 | HD | 10 | 7 | 258,921 | 217,483 | 248,742 | 243,413 | 5,463 | 2.09 | 2.55 | 3.87 | 6,274 | 2.41 | 2.61 | 3.87 | 2.04 | 2.38 | 9 | 8 | 0 | 6 | 4 | 0.00 | 0.50 | 0.50 | 19.03 | 4.22 | 6.96 | 1 | 1,512 | 0.68 |
| 15 | MD | 10 | 5 | 228,993 | 217,387 | 221,472 | 198,372 | 5,644 | 2.59 | 2.26 | 5.88 | 4,717 | 2.19 | 2.24 | 4.38 | 2.55 | 3.00 | 10 | 9 | 4 | 6 | 0 | 0.34 | 0.52 | 0.15 | 5.40 | 3.55 | 16.89 | 0 | 0 | 0.00 |
| 15 | Mixed | 10 | 4 | 231,619 | 217,579 | 222,764 | 202,324 | 6,215 | 2.80 | 2.81 | 7.35 | 8,937 | 4.15 | 3.24 | 7.35 | 2.74 | 3.37 | 9 | 9 | 2 | 7 | 1 | 0.49 | 0.37 | 0.14 | 6.55 | 4.11 | 15.85 | 1 | 15 | 0.01 |
| 15 | LD | 10 | 9 | 218,635 | 217,579 | 201,860 | 159,240 | 1,056 | 0.48 | 0.18 | 1.62 | 1,173 | 0.53 | 0.22 | 1.62 | 0.47 | 0.54 | 8 | 5 | 10 | 0 | 0 | 0.82 | 0.17 | 0.02 | 0.48 | 8.43 | 39.26 | 1 | 3,908 | 1.72 |
| 30 | HD | 10 | 6 | 230,892 | 194,714 | 221,511 | 216,533 | 5,230 | 2.26 | 2.56 | 4.02 | 6,747 | 2.91 | 2.66 | 4.02 | 2.17 | 2.79 | 8 | 8 | 0 | 6 | 4 | 0.06 | 0.46 | 0.48 | 18.54 | 4.39 | 7.31 | 2 | 1,896 | 0.91 |
| 30 | MD | 10 | 4 | 206,002 | 194,687 | 197,033 | 175,370 | 6,382 | 3.27 | 2.28 | 7.63 | 3,864 | 1.97 | 1.90 | 3.00 | 2.96 | 3.64 | 10 | 10 | 5 | 5 | 0 | 0.41 | 0.46 | 0.13 | 5.87 | 4.74 | 19.15 | 0 | 0 | 0.00 |
| 30 | Mixed | 10 | 3 | 208,718 | 194,733 | 198,522 | 179,054 | 7,466 | 3.72 | 3.70 | 7.41 | 7,323 | 3.92 | 2.83 | 7.41 | 3.64 | 4.23 | 10 | 10 | 2 | 7 | 1 | 0.45 | 0.40 | 0.15 | 7.27 | 5.26 | 18.13 | 0 | 0 | 0.00 |
| 30 | LD | 10 | 9 | 195,703 | 194,714 | 180,922 | 140,122 | 989 | 0.50 | 0.19 | 1.66 | 1,099 | 0.56 | 0.19 | 1.66 | 0.49 | 0.60 | 9 | 4 | 10 | 0 | 0 | 0.81 | 0.17 | 0.02 | 0.50 | 8.35 | 42.04 | 1 | 1,363 | 0.67 |
| 45 | HD | 10 | 6 | 207,317 | 175,307 | 198,388 | 193,644 | 5,241 | 2.55 | 2.73 | 4.11 | 6,619 | 3.13 | 3.02 | 4.11 | 2.45 | 3.16 | 8 | 9 | 0 | 6 | 4 | 0.06 | 0.47 | 0.48 | 18.22 | 4.67 | 7.85 | 1 | 4,347 | 2.37 |
| 45 | MD | 10 | 6 | 186,049 | 175,307 | 176,573 | 155,785 | 6,386 | 3.58 | 2.63 | 8.86 | 4,660 | 2.68 | 2.16 | 5.91 | 3.55 | 3.81 | 10 | 10 | 5 | 5 | 0 | 0.45 | 0.44 | 0.11 | 6.16 | 5.57 | 21.29 | 0 | 0 | 0.00 |
| 45 | Mixed | 10 | 7 | 188,869 | 175,307 | 176,983 | 159,216 | 8,929 | 4.98 | 5.01 | 9.28 | 8,257 | 4.45 | 4.17 | 6.90 | 4.65 | 5.23 | 10 | 10 | 4 | 5 | 1 | 0.54 | 0.34 | 0.11 | 7.80 | 6.89 | 20.36 | 0 | 0 | 0.00 |
| 45 | LD | 10 | 9 | 176,002 | 175,307 | 162,316 | 123,468 | 695 | 0.38 | 0.17 | 1.61 | 772 | 0.42 | 0.20 | 1.61 | 0.37 | 0.43 | 8 | 5 | 10 | 0 | 0 | 0.85 | 0.13 | 0.02 | 0.38 | 8.70 | 45.30 | 1 | 3,825 | 2.08 |
| 60 | HD | 10 | 6 | 187,225 | 159,462 | 178,887 | 174,531 | 4,944 | 2.69 | 2.78 | 5.68 | 6,121 | 3.20 | 3.15 | 4.04 | 2.54 | 3.50 | 8 | 9 | 0 | 6 | 4 | 0.07 | 0.47 | 0.46 | 17.39 | 4.87 | 8.14 | 1 | 4,349 | 2.66 |
| 60 | MD | 10 | 9 | 169,107 | 159,462 | 159,508 | 139,407 | 6,111 | 3.77 | 3.03 | 10.36 | 5,948 | 3.72 | 2.82 | 10.36 | 3.74 | 3.91 | 10 | 10 | 5 | 5 | 0 | 0.43 | 0.46 | 0.11 | 6.09 | 6.27 | 23.32 | 0 | 0 | 0.00 |
| 60 | Mixed | 10 | 8 | 171,821 | 159,462 | 159,716 | 142,533 | 8,632 | 5.28 | 5.12 | 8.22 | 7,923 | 4.69 | 4.03 | 7.91 | 5.22 | 5.44 | 10 | 10 | 5 | 4 | 1 | 0.51 | 0.37 | 0.12 | 7.83 | 7.78 | 22.42 | 0 | 0 | 0.00 |
| 60 | LD | 10 | 10 | 160,106 | 159,462 | 146,963 | 109,496 | 644 | 0.40 | 0.19 | 1.32 | 644 | 0.40 | 0.19 | 1.32 | 0.39 | 0.42 | 9 | 5 | 10 | 0 | 0 | 0.85 | 0.13 | 0.02 | 0.40 | 9.31 | 49.32 | 0 | 0 | 0.00 |
| 75 | HD | 10 | 7 | 170,802 | 146,942 | 163,029 | 159,756 | 4,683 | 2.79 | 2.87 | 6.23 | 6,129 | 3.64 | 3.45 | 6.23 | 2.74 | 4.28 | 8 | 8 | 0 | 6 | 4 | 0.06 | 0.47 | 0.47 | 16.20 | 4.95 | 7.75 | 2 | 7,589 | 4.98 |
| 75 | MD | 10 | 10 | 155,755 | 146,942 | 145,969 | 126,759 | 5,898 | 3.95 | 3.24 | 11.08 | 5,898 | 3.95 | 3.24 | 11.08 | 3.92 | 4.02 | 10 | 10 | 5 | 5 | 0 | 0.41 | 0.47 | 0.12 | 6.06 | 6.99 | 25.00 | 0 | 0 | 0.00 |
| 75 | Mixed | 10 | 8 | 158,368 | 146,942 | 146,146 | 129,634 | 8,474 | 5.64 | 4.88 | 9.77 | 7,726 | 4.97 | 4.14 | 9.14 | 5.61 | 5.73 | 10 | 10 | 5 | 4 | 1 | 0.49 | 0.39 | 0.12 | 7.87 | 8.58 | 24.13 | 0 | 0 | 0.00 |
| 75 | LD | 10 | 10 | 147,619 | 146,942 | 134,919 | 98,853 | 677 | 0.46 | 0.22 | 1.38 | 677 | 0.46 | 0.22 | 1.38 | 0.46 | 0.47 | 9 | 6 | 10 | 0 | 0 | 0.87 | 0.12 | 0.02 | 0.46 | 9.81 | 52.53 | 0 | 0 | 0.00 |

## T4 Low premium of the faster options: exp_lowprem vs exp_base, seeds 1-10

Scope: Means, medians, maxima and counts over all 10 instances of a row; AP_ columns over the All_Proven instances of the row only.

| DI_Scenario | Setting | N | All_Proven | Mean_Opt_LB | Mean_LB_fm0 | Mean_LB_fm1 | Mean_LB_fm2 | Mean_VoD | Mean_VoD_pct | Median_VoD_pct | Max_VoD_pct | AP_Mean_VoD | AP_Mean_VoD_pct | AP_Median_VoD_pct | AP_Max_VoD_pct | Mean_VoD_Low_pct | Mean_VoD_High_pct | Positive_Certain | Positive_Point | Best_fm0 | Best_fm1 | Best_fm2 | Mean_Share_Mode0 | Mean_Share_Mode1 | Mean_Share_Mode2 | Mean_Gain_fm0_pct | Mean_Gain_fm1_pct | Mean_Gain_fm2_pct | Floor_Applied | Max_Floor_Amount | Max_Floor_Amount_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HD | exp_base (seed 1-10) | 10 | 8 | 76,105 | 63,938 | 72,996 | 71,187 | 2,033 | 2.71 | 3.16 | 4.16 | 2,316 | 3.07 | 3.32 | 4.16 | 2.64 | 2.99 | 9 | 9 | 0 | 6 | 4 | 0.00 | 0.51 | 0.49 | 18.83 | 4.50 | 7.31 | 0 | 0 | 0.00 |
| HD | exp_lowprem | 10 | 7 | 87,939 | 63,938 | 78,907 | 87,921 | 18 | 0.02 | 0.00 | 0.13 | 26 | 0.03 | 0.00 | 0.13 | 0.00 | 0.23 | 1 | 0 | 0 | 0 | 10 | 0.00 | 0.02 | 0.98 | 37.17 | 11.36 | 0.02 | 2 | 1,606 | 1.70 |
| MD | exp_base (seed 1-10) | 10 | 9 | 67,725 | 63,938 | 65,038 | 57,861 | 1,863 | 2.92 | 2.57 | 6.81 | 1,646 | 2.49 | 2.53 | 5.33 | 2.87 | 3.07 | 10 | 10 | 5 | 5 | 0 | 0.38 | 0.50 | 0.13 | 5.84 | 4.48 | 18.31 | 0 | 0 | 0.00 |
| MD | exp_lowprem | 10 | 7 | 73,575 | 63,938 | 70,783 | 72,442 | 586 | 0.87 | 1.03 | 1.69 | 710 | 1.05 | 1.22 | 1.69 | 0.78 | 1.06 | 8 | 8 | 0 | 2 | 8 | 0.12 | 0.35 | 0.53 | 14.87 | 3.95 | 1.79 | 1 | 948 | 0.94 |
| Mixed | exp_base (seed 1-10) | 10 | 9 | 68,747 | 63,938 | 65,835 | 59,556 | 2,160 | 3.25 | 2.88 | 5.76 | 2,215 | 3.30 | 2.98 | 5.76 | 3.19 | 3.40 | 10 | 10 | 3 | 6 | 1 | 0.41 | 0.43 | 0.16 | 7.37 | 4.65 | 16.81 | 0 | 0 | 0.00 |
| Mixed | exp_lowprem | 10 | 8 | 75,549 | 63,938 | 71,827 | 74,317 | 806 | 1.14 | 1.14 | 2.34 | 969 | 1.38 | 1.41 | 2.34 | 1.06 | 1.33 | 9 | 9 | 0 | 1 | 9 | 0.04 | 0.35 | 0.61 | 17.91 | 5.16 | 1.86 | 0 | 0 | 0.00 |
| LD | exp_base (seed 1-10) | 10 | 10 | 64,290 | 63,938 | 59,468 | 46,043 | 352 | 0.54 | 0.24 | 1.94 | 352 | 0.54 | 0.24 | 1.94 | 0.52 | 0.56 | 9 | 5 | 10 | 0 | 0 | 0.80 | 0.18 | 0.02 | 0.54 | 8.61 | 41.70 | 0 | 0 | 0.00 |
| LD | exp_lowprem | 10 | 10 | 66,240 | 63,938 | 65,655 | 60,148 | 432 | 0.67 | 0.44 | 2.19 | 432 | 0.67 | 0.44 | 2.19 | 0.64 | 0.71 | 10 | 7 | 1 | 9 | 0 | 0.29 | 0.65 | 0.05 | 3.51 | 0.93 | 10.45 | 0 | 0 | 0.00 |

## T5 Scale (exp_scale, optimal policy, time limit 3600 s)

Scope: All 10 runs of a stage, proven or not.

| Stage | K | I | J | R | Gamma | N | Proven | Gap_mean | Gap_median | Gap_max | Gap_le_0.5 | Gap_le_1.0 | Time_mean | Time_median | Time_max | Iter_mean | Iter_max | Scenarios_mean | MP_Share | MP_BinVars_mean | MP_Constrs_First_mean | Proven_raw | Gap_raw_max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base | 3 | 5 | 10 | 50 | 10 | 10 | 9 | 0.12 | 0.12 | 0.26 | 10 | 10 | 882.41 | 437.79 | 3602.06 | 3.00 | 8 | 5.10 | 0.99 | 2175.00 | 52139.10 | 9 | 0.26 |
| s2 | 3 | 5 | 10 | 100 | 20 | 10 | 6 | 0.21 | 0.13 | 0.54 | 9 | 10 | 1733.46 | 878.70 | 3602.69 | 2.60 | 5 | 5.00 | 0.86 | 4325.00 | 103295.40 | 6 | 0.54 |
| s2b | 3 | 5 | 10 | 150 | 30 | 10 | 4 | 0.43 | 0.36 | 1.36 | 8 | 9 | 2594.63 | 3601.98 | 3609.42 | 1.70 | 3 | 4.30 | 0.52 | 6475.00 | 154452.30 | 4 | 1.36 |
| s3 | 5 | 5 | 15 | 100 | 20 | 10 | 2 | 0.56 | 0.31 | 2.35 | 6 | 9 | 3290.21 | 3603.42 | 3640.30 | 2.50 | 5 | 5.30 | 0.90 | 6340.00 | 255003.00 | 2 | 2.85 |

Note: Gap_pct, Proven and Time use corrected values; Proven_raw and Gap_raw_max use the values of the original result files. Times of runs that were not proven are the recorded times.

## T6 Solution statistics

Scope: All runs of a row; Unproven_Gap columns over the runs that are not Proven only.

| Group | DI_Scenario | Policy | Runs | Proven | Time_N | Time_median | Time_mean | Time_max | Iter_mean | Iter_max | Iter_eq_1 | Unproven_Gap_median | Unproven_Gap_max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| exp_base | all | optimal | 200 | 189 | 200 | 150.69 | 359.94 | 1810.08 | 2.11 | 10 | 102 | 0.80 | 4.17 |
| exp_base | all | fm0 | 200 | 200 | 200 | 4.58 | 5.70 | 44.26 | 1.06 | 4 | 196 |  |  |
| exp_base | all | fm1 | 200 | 200 | 200 | 7.38 | 31.59 | 1331.34 | 1.82 | 22 | 140 |  |  |
| exp_base | all | fm2 | 200 | 200 | 200 | 8.89 | 12.67 | 140.52 | 2.32 | 13 | 17 |  |  |
| exp_cost | all | optimal | 600 | 580 | 598 | 109.50 | 267.84 | 1804.81 | 1.87 | 11 | 341 | 0.87 | 4.82 |
| exp_cost | all | fm0 | 600 | 600 | 600 | 4.64 | 4.89 | 13.42 | 1.00 | 1 | 600 |  |  |
| exp_cost | all | fm1 | 600 | 585 | 600 | 8.96 | 70.69 | 1801.88 | 2.47 | 34 | 271 | 0.94 | 4.79 |
| exp_cost | all | fm2 | 600 | 599 | 600 | 6.66 | 20.93 | 1801.12 | 2.41 | 19 | 115 | 0.59 | 0.59 |
| exp_gamma | all | optimal | 200 | 147 | 200 | 485.13 | 812.05 | 1811.29 | 1.51 | 6 | 129 | 0.58 | 10.47 |
| exp_gamma | all | fm0 | 200 | 197 | 200 | 22.32 | 78.54 | 1803.42 | 1.30 | 12 | 192 | 0.28 | 0.44 |
| exp_gamma | all | fm1 | 200 | 187 | 199 | 43.81 | 186.51 | 1806.13 | 1.71 | 13 | 171 | 1.48 | 8.02 |
| exp_gamma | all | fm2 | 200 | 195 | 200 | 70.43 | 154.57 | 1804.17 | 2.44 | 18 | 17 | 0.71 | 1.57 |
| exp_scale | all | optimal | 40 | 21 | 40 | 2194.15 | 2125.18 | 3640.30 | 2.45 | 8 | 11 | 0.41 | 2.35 |
| exp_lowprem | all | optimal | 40 | 35 | 40 | 253.60 | 544.91 | 1801.81 | 2.85 | 9 | 17 | 1.62 | 2.41 |
| exp_lowprem | all | fm0 | 40 | 40 | 40 | 3.09 | 8.09 | 52.05 | 1.30 | 4 | 36 |  |  |
| exp_lowprem | all | fm1 | 40 | 36 | 40 | 7.72 | 336.33 | 1801.94 | 5.10 | 20 | 26 | 2.32 | 4.73 |
| exp_lowprem | all | fm2 | 40 | 39 | 40 | 14.19 | 100.82 | 1800.91 | 3.23 | 19 | 18 | 0.63 | 0.63 |
| exp_base | HD | optimal | 50 | 46 | 50 | 257.69 | 460.43 | 1810.08 | 2.62 | 10 | 15 | 1.63 | 4.17 |
| exp_base | HD | fm0 | 50 | 50 | 50 | 4.66 | 5.57 | 44.26 | 1.06 | 4 | 49 |  |  |
| exp_base | HD | fm1 | 50 | 50 | 50 | 8.01 | 62.04 | 1331.34 | 2.60 | 22 | 30 |  |  |
| exp_base | HD | fm2 | 50 | 50 | 50 | 9.29 | 19.56 | 140.52 | 3.10 | 13 | 1 |  |  |
| exp_base | MD | optimal | 50 | 48 | 50 | 157.65 | 327.97 | 1801.59 | 1.94 | 8 | 27 | 1.38 | 2.48 |
| exp_base | MD | fm0 | 50 | 50 | 50 | 4.48 | 5.87 | 43.69 | 1.06 | 4 | 49 |  |  |
| exp_base | MD | fm1 | 50 | 50 | 50 | 7.42 | 25.43 | 794.77 | 1.52 | 14 | 38 |  |  |
| exp_base | MD | fm2 | 50 | 50 | 50 | 7.58 | 8.58 | 18.91 | 1.96 | 4 | 6 |  |  |
| exp_base | Mixed | optimal | 50 | 45 | 50 | 381.13 | 566.34 | 1801.54 | 2.82 | 9 | 11 | 0.38 | 3.81 |
| exp_base | Mixed | fm0 | 50 | 50 | 50 | 4.63 | 5.69 | 36.64 | 1.06 | 4 | 49 |  |  |
| exp_base | Mixed | fm1 | 50 | 50 | 50 | 6.92 | 26.71 | 691.27 | 1.72 | 13 | 38 |  |  |
| exp_base | Mixed | fm2 | 50 | 50 | 50 | 8.57 | 10.66 | 30.72 | 2.12 | 4 | 6 |  |  |
| exp_base | LD | optimal | 50 | 50 | 50 | 65.76 | 85.04 | 920.23 | 1.06 | 4 | 49 |  |  |
| exp_base | LD | fm0 | 50 | 50 | 50 | 4.62 | 5.65 | 38.40 | 1.06 | 4 | 49 |  |  |
| exp_base | LD | fm1 | 50 | 50 | 50 | 7.25 | 12.18 | 209.25 | 1.46 | 8 | 34 |  |  |
| exp_base | LD | fm2 | 50 | 50 | 50 | 9.45 | 11.90 | 38.48 | 2.10 | 4 | 4 |  |  |

Note: Time statistics leave out the 3 runs with Correction = rerun (they were solved on another machine); counts, iterations and gaps include them (rerun values).

## T7 Worst-case scenario (evaluation.csv)

Scope: All evaluation rows of a row (all runs, proven or not).

| Group | DI_Scenario | Policy | Rows | Sort_Rule_Match_share | Dir_decrease | Dir_increase | Dir_mixed | Dir_none |
|---|---|---|---|---|---|---|---|---|
| exp_base | HD | optimal | 50 | 0.86 | 44 | 0 | 6 | 0 |
| exp_base | HD | fm0 | 50 | 0.90 | 43 | 7 | 0 | 0 |
| exp_base | HD | fm1 | 50 | 0.74 | 49 | 0 | 1 | 0 |
| exp_base | HD | fm2 | 50 | 0.68 | 49 | 0 | 1 | 0 |
| exp_base | MD | optimal | 50 | 0.80 | 39 | 9 | 2 | 0 |
| exp_base | MD | fm0 | 50 | 0.90 | 43 | 7 | 0 | 0 |
| exp_base | MD | fm1 | 50 | 0.88 | 47 | 3 | 0 | 0 |
| exp_base | MD | fm2 | 50 | 0.96 | 50 | 0 | 0 | 0 |
| exp_base | Mixed | optimal | 50 | 0.80 | 42 | 7 | 1 | 0 |
| exp_base | Mixed | fm0 | 50 | 0.88 | 43 | 7 | 0 | 0 |
| exp_base | Mixed | fm1 | 50 | 0.88 | 46 | 3 | 1 | 0 |
| exp_base | Mixed | fm2 | 50 | 0.92 | 50 | 0 | 0 | 0 |
| exp_base | LD | optimal | 50 | 0.82 | 44 | 6 | 0 | 0 |
| exp_base | LD | fm0 | 50 | 0.90 | 43 | 7 | 0 | 0 |
| exp_base | LD | fm1 | 50 | 0.80 | 44 | 6 | 0 | 0 |
| exp_base | LD | fm2 | 50 | 1.00 | 49 | 1 | 0 | 0 |
| exp_cost | all | optimal | 600 | 0.78 | 515 | 70 | 15 | 0 |
| exp_cost | all | fm0 | 600 | 0.88 | 528 | 72 | 0 | 0 |
| exp_cost | all | fm1 | 600 | 0.88 | 543 | 38 | 19 | 0 |
| exp_cost | all | fm2 | 600 | 0.88 | 586 | 5 | 9 | 0 |
| exp_gamma | all | optimal | 200 | 0.82 | 122 | 65 | 13 | 0 |
| exp_gamma | all | fm0 | 200 | 0.70 | 178 | 16 | 6 | 0 |
| exp_gamma | all | fm1 | 200 | 0.82 | 168 | 24 | 8 | 0 |
| exp_gamma | all | fm2 | 200 | 0.89 | 196 | 2 | 2 | 0 |
| exp_scale | all | optimal | 40 | 0.82 | 26 | 13 | 1 | 0 |
| exp_lowprem | all | optimal | 40 | 0.65 | 34 | 2 | 4 | 0 |
| exp_lowprem | all | fm0 | 40 | 0.78 | 36 | 4 | 0 | 0 |
| exp_lowprem | all | fm1 | 40 | 0.70 | 31 | 4 | 5 | 0 |
| exp_lowprem | all | fm2 | 40 | 0.62 | 35 | 2 | 3 | 0 |

Note: Rows of evaluation.csv are the original ones; the runs replaced by a rerun keep their original evaluation row (exp_cost 2, exp_gamma 1).

## T8 Cost composition (exp_base evaluation.csv, means)

Scope: Means over all evaluation rows of a row (50 runs, proven or not).

| DI_Scenario | Policy | Rows | Nominal_Profit | Worst_Profit | Nominal_revenue | Nominal_production | Nominal_inbound | Nominal_handling | Nominal_lastmile | Nominal_shortage_penalty | DC_Fixed_Cost | Plant_Fixed_Cost | Worst_revenue | Worst_production | Worst_inbound | Worst_handling | Worst_lastmile | Worst_shortage_penalty | Nominal_Fill | Worst_Fill | Nominal_DC_Use | Nominal_Lastmile_Share |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HD | optimal | 50 | 102,824 | 83,069 | 356,243 | 184,115 | 9,983 | 5,268 | 24,565 | 366 | 15,702 | 13,420 | 305,219 | 157,725 | 8,523 | 4,513 | 21,074 | 1,193 | 1.00 | 0.99 | 0.75 | 0.44 |
| HD | fm0 | 50 | 83,532 | 67,954 | 256,893 | 133,333 | 5,869 | 3,530 | 7,427 | 562 | 9,317 | 13,324 | 223,267 | 115,833 | 5,041 | 3,057 | 6,426 | 2,316 | 0.99 | 0.98 | 0.94 | 0.29 |
| HD | fm1 | 50 | 97,685 | 78,919 | 325,865 | 168,462 | 8,710 | 4,566 | 17,363 | 341 | 15,359 | 13,379 | 277,535 | 143,491 | 7,400 | 3,889 | 14,912 | 188 | 1.00 | 1.00 | 0.69 | 0.38 |
| HD | fm2 | 50 | 98,731 | 79,160 | 381,384 | 196,900 | 11,236 | 5,831 | 38,508 | 316 | 16,234 | 13,629 | 325,436 | 168,019 | 9,623 | 4,975 | 33,617 | 179 | 1.00 | 1.00 | 0.80 | 0.53 |
| MD | optimal | 50 | 87,655 | 72,542 | 288,771 | 149,429 | 7,088 | 3,813 | 14,239 | 1,242 | 11,944 | 13,362 | 255,292 | 132,030 | 6,219 | 3,381 | 12,559 | 3,256 | 0.99 | 0.97 | 0.84 | 0.38 |
| MD | fm0 | 50 | 83,532 | 67,954 | 256,893 | 133,333 | 5,869 | 3,530 | 7,427 | 562 | 9,317 | 13,324 | 223,267 | 115,833 | 5,041 | 3,057 | 6,426 | 2,316 | 0.99 | 0.98 | 0.94 | 0.29 |
| MD | fm1 | 50 | 86,966 | 69,754 | 297,434 | 153,900 | 7,959 | 4,290 | 16,168 | 323 | 14,520 | 13,309 | 255,115 | 132,019 | 6,810 | 3,691 | 13,935 | 1,078 | 1.00 | 0.99 | 0.66 | 0.38 |
| MD | fm2 | 50 | 81,035 | 63,922 | 328,303 | 169,706 | 9,765 | 4,990 | 33,264 | 47 | 16,147 | 13,348 | 279,375 | 144,419 | 8,345 | 4,245 | 28,949 | 0 | 1.00 | 1.00 | 0.69 | 0.52 |
| Mixed | optimal | 50 | 88,539 | 73,186 | 291,453 | 150,870 | 7,028 | 4,006 | 14,327 | 1,183 | 12,155 | 13,345 | 255,459 | 132,180 | 6,094 | 3,521 | 12,528 | 2,449 | 0.99 | 0.98 | 0.83 | 0.38 |
| Mixed | fm0 | 50 | 83,538 | 67,954 | 256,903 | 133,338 | 5,869 | 3,530 | 7,428 | 559 | 9,317 | 13,324 | 223,267 | 115,833 | 5,041 | 3,057 | 6,426 | 2,316 | 0.99 | 0.98 | 0.94 | 0.29 |
| Mixed | fm1 | 50 | 87,185 | 69,930 | 297,851 | 154,073 | 7,934 | 4,209 | 16,168 | 317 | 14,657 | 13,308 | 255,996 | 132,433 | 6,801 | 3,627 | 13,943 | 1,299 | 1.00 | 0.99 | 0.66 | 0.38 |
| Mixed | fm2 | 50 | 81,631 | 64,480 | 330,039 | 170,563 | 9,675 | 5,063 | 33,481 | 72 | 16,146 | 13,407 | 280,968 | 145,208 | 8,258 | 4,309 | 29,160 | 0 | 1.00 | 1.00 | 0.69 | 0.52 |
| LD | optimal | 50 | 83,821 | 68,369 | 259,975 | 134,857 | 5,954 | 3,652 | 8,300 | 604 | 9,407 | 13,380 | 225,552 | 116,976 | 5,135 | 3,155 | 7,169 | 1,961 | 0.99 | 0.98 | 0.94 | 0.31 |
| LD | fm0 | 50 | 83,532 | 67,954 | 256,893 | 133,333 | 5,869 | 3,530 | 7,427 | 562 | 9,317 | 13,324 | 223,267 | 115,833 | 5,041 | 3,057 | 6,426 | 2,316 | 0.99 | 0.98 | 0.94 | 0.29 |
| LD | fm1 | 50 | 77,476 | 62,554 | 268,948 | 139,395 | 6,601 | 3,775 | 16,677 | 611 | 10,971 | 13,442 | 233,454 | 120,972 | 5,668 | 3,290 | 14,523 | 2,034 | 0.99 | 0.98 | 0.85 | 0.44 |
| LD | fm2 | 50 | 64,655 | 50,153 | 279,222 | 144,595 | 8,075 | 4,191 | 28,870 | 40 | 15,617 | 13,181 | 238,276 | 123,366 | 6,902 | 3,569 | 25,167 | 321 | 1.00 | 1.00 | 0.62 | 0.51 |

Note: exp_base has no corrected run.

## T9a Facilities (exp_base), by DI and policy

Scope: All 50 runs of a row.

| DI_Scenario | Policy | Runs | Mean_DCs | DCs_1 | DCs_2 | Mean_Plants |
|---|---|---|---|---|---|---|
| HD | optimal | 50 | 2.00 | 0 | 50 | 3.00 |
| HD | fm0 | 50 | 1.06 | 47 | 3 | 3.00 |
| HD | fm1 | 50 | 2.00 | 0 | 50 | 3.00 |
| HD | fm2 | 50 | 2.00 | 0 | 50 | 3.00 |
| MD | optimal | 50 | 1.48 | 26 | 24 | 3.00 |
| MD | fm0 | 50 | 1.06 | 47 | 3 | 3.00 |
| MD | fm1 | 50 | 1.94 | 3 | 47 | 3.00 |
| MD | fm2 | 50 | 2.00 | 0 | 50 | 3.00 |
| Mixed | optimal | 50 | 1.52 | 24 | 26 | 3.00 |
| Mixed | fm0 | 50 | 1.06 | 47 | 3 | 3.00 |
| Mixed | fm1 | 50 | 1.94 | 3 | 47 | 3.00 |
| Mixed | fm2 | 50 | 2.00 | 0 | 50 | 3.00 |
| LD | optimal | 50 | 1.08 | 46 | 4 | 3.00 |
| LD | fm0 | 50 | 1.06 | 47 | 3 | 3.00 |
| LD | fm1 | 50 | 1.34 | 33 | 17 | 3.00 |
| LD | fm2 | 50 | 1.92 | 4 | 46 | 3.00 |

## T9b Facilities (exp_base): optimal vs best uniform policy, by DI

Scope: All 50 instances of a DI scenario.

| DI_Scenario | Instances | Opt_DCs_differ_from_Best_Uniform | Opt_Plants_differ_from_Best_Uniform | All_four_same_DCs |
|---|---|---|---|---|
| HD | 50 | 12 | 4 | 0 |
| MD | 50 | 18 | 5 | 0 |
| Mixed | 50 | 19 | 5 | 0 |
| LD | 50 | 2 | 0 | 3 |

Note: Opened_Plants compared as sets per product.

## V1 Counts

Scope: Checks.

| Item | Value |
|---|---|
| runs | 4200 |
| Correction rerun | 3 |
| Correction lb_recalc | 13 |
| Correction none | 4184 |
| instances exp_base | 200 |
| instances exp_cost | 600 |
| instances exp_gamma | 200 |
| instances exp_scale | 40 |
| instances exp_lowprem | 40 |
| runs where Proven_raw differs from the TOL rule on raw values | 1 |

## V2 All_Proven mean VoD_pct vs summary.csv

Scope: All_Proven instances; summary.csv uses the run flags, a threshold of 100 and no floor.

| Table | DI_Scenario | Group | AP_N_here | AP_N_summary | AP_Mean_VoD_pct_here | Mean_VoD_pct_summary | Diff_pp | Over_0.01pp | Reasons | TC_Scale | Gamma |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | HD | exp_base | 46 | 46 | 2.19 | 2.19 | 0.00 | no |  |  |  |
| T1 | MD | exp_base | 48 | 48 | 2.32 | 2.31 | 0.00 | no |  |  |  |
| T1 | Mixed | exp_base | 45 | 45 | 3.10 | 3.10 | 0.00 | no |  |  |  |
| T1 | LD | exp_base | 50 | 50 | 0.55 | 0.52 | 0.02 | yes | threshold100(+0.0584pp); threshold100(+0.1445pp); threshold100(+0.0923pp); threshold100(+0.0822pp); threshold100(+0.0545pp); threshold100(+0.0814pp); threshold100(+0.1366pp); threshold100(+0.0647pp); threshold100(+0.1528pp); threshold100(+0.0586pp); threshold100(+0.0516pp); threshold100(+0.1255pp); threshold100(+0.0050pp); threshold100(+0.0981pp) |  |  |
| T2 | HD | exp_cost | 41 | 41 | 0.25 | 0.24 | 0.01 | no |  | 0.50 |  |
| T2 | MD | exp_cost | 44 | 44 | 1.53 | 1.52 | 0.00 | no |  | 0.50 |  |
| T2 | Mixed | exp_cost | 41 | 41 | 1.84 | 1.84 | 0.00 | no |  | 0.50 |  |
| T2 | LD | exp_cost | 50 | 50 | 0.96 | 0.96 | 0.00 | no |  | 0.50 |  |
| T2 | HD | exp_base | 46 | 46 | 2.19 | 2.19 | 0.00 | no |  | 1.00 |  |
| T2 | MD | exp_base | 48 | 48 | 2.32 | 2.31 | 0.00 | no |  | 1.00 |  |
| T2 | Mixed | exp_base | 45 | 45 | 3.10 | 3.10 | 0.00 | no |  | 1.00 |  |
| T2 | LD | exp_base | 50 | 50 | 0.55 | 0.52 | 0.02 | yes | threshold100(+0.0584pp); threshold100(+0.1445pp); threshold100(+0.0923pp); threshold100(+0.0822pp); threshold100(+0.0545pp); threshold100(+0.0814pp); threshold100(+0.1366pp); threshold100(+0.0647pp); threshold100(+0.1528pp); threshold100(+0.0586pp); threshold100(+0.0516pp); threshold100(+0.1255pp); threshold100(+0.0050pp); threshold100(+0.0981pp) | 1.00 |  |
| T2 | HD | exp_cost | 48 | 48 | 2.05 | 2.04 | 0.00 | no |  | 1.50 |  |
| T2 | MD | exp_cost | 49 | 49 | 2.50 | 2.50 | 0.00 | no |  | 1.50 |  |
| T2 | Mixed | exp_cost | 49 | 48 | 3.23 | 3.17 | 0.06 | yes | membership(here only, corr=rerun) | 1.50 |  |
| T2 | LD | exp_cost | 50 | 50 | 0.30 | 0.28 | 0.02 | yes | threshold100(+0.0012pp); threshold100(+0.0895pp); threshold100(+0.1030pp); threshold100(+0.0740pp); threshold100(+0.0925pp); threshold100(+0.1317pp); threshold100(+0.0141pp); threshold100(+0.0090pp); threshold100(+0.0633pp); threshold100(+0.0336pp); threshold100(+0.1368pp); threshold100(+0.0653pp); threshold100(+0.0024pp); threshold100(+0.1523pp); threshold100(+0.0249pp) | 1.50 |  |
| T2 | HD | exp_cost | 50 | 50 | 2.84 | 2.84 | 0.00 | no |  | 2.00 |  |
| T2 | MD | exp_cost | 50 | 50 | 1.83 | 1.83 | 0.00 | no |  | 2.00 |  |
| T2 | Mixed | exp_cost | 50 | 49 | 2.73 | 2.70 | 0.03 | yes | membership(here only, corr=rerun) | 2.00 |  |
| T2 | LD | exp_cost | 50 | 50 | 0.17 | 0.16 | 0.02 | yes | threshold100(+0.0171pp); threshold100(+0.0470pp); threshold100(+0.0391pp); threshold100(+0.0953pp); threshold100(+0.0887pp); threshold100(+0.0060pp); threshold100(+0.0153pp); threshold100(+0.0950pp); threshold100(+0.1293pp); threshold100(+0.0333pp); threshold100(+0.0072pp); threshold100(+0.0665pp); threshold100(+0.0746pp); threshold100(+0.1241pp); threshold100(+0.0193pp) | 2.00 |  |
| T3 | HD | exp_gamma | 7 | 7 | 2.41 | 2.41 | 0.00 | no |  |  | 15.00 |
| T3 | MD | exp_gamma | 5 | 5 | 2.19 | 2.19 | 0.00 | no |  |  | 15.00 |
| T3 | Mixed | exp_gamma | 4 | 4 | 4.15 | 4.15 | 0.00 | no |  |  | 15.00 |
| T3 | LD | exp_gamma | 9 | 9 | 0.53 | 0.53 | 0.00 | no |  |  | 15.00 |
| T3 | HD | exp_gamma | 6 | 6 | 2.91 | 2.91 | 0.00 | no |  |  | 30.00 |
| T3 | MD | exp_gamma | 4 | 4 | 1.97 | 1.97 | 0.00 | no |  |  | 30.00 |
| T3 | Mixed | exp_gamma | 3 | 3 | 3.92 | 3.92 | 0.00 | no |  |  | 30.00 |
| T3 | LD | exp_gamma | 9 | 9 | 0.56 | 0.56 | 0.00 | no |  |  | 30.00 |
| T3 | HD | exp_gamma | 6 | 6 | 3.13 | 3.13 | 0.00 | no |  |  | 45.00 |
| T3 | MD | exp_gamma | 6 | 6 | 2.68 | 2.68 | 0.00 | no |  |  | 45.00 |
| T3 | Mixed | exp_gamma | 7 | 7 | 4.45 | 4.45 | 0.00 | no |  |  | 45.00 |
| T3 | LD | exp_gamma | 9 | 9 | 0.42 | 0.42 | 0.00 | no |  |  | 45.00 |
| T3 | HD | exp_gamma | 6 | 6 | 3.20 | 3.20 | 0.00 | no |  |  | 60.00 |
| T3 | MD | exp_gamma | 9 | 9 | 3.72 | 3.72 | 0.00 | no |  |  | 60.00 |
| T3 | Mixed | exp_gamma | 8 | 8 | 4.69 | 4.69 | 0.00 | no |  |  | 60.00 |
| T3 | LD | exp_gamma | 10 | 10 | 0.40 | 0.40 | 0.00 | no |  |  | 60.00 |
| T3 | HD | exp_gamma | 7 | 7 | 3.64 | 3.64 | 0.00 | no |  |  | 75.00 |
| T3 | MD | exp_gamma | 10 | 10 | 3.95 | 3.95 | 0.00 | no |  |  | 75.00 |
| T3 | Mixed | exp_gamma | 8 | 8 | 4.97 | 4.97 | 0.00 | no |  |  | 75.00 |
| T3 | LD | exp_gamma | 10 | 10 | 0.46 | 0.46 | 0.00 | no |  |  | 75.00 |

## V3 Instances with Floor_Applied

Scope: All instances with Floor_Applied.

| Group | Instance | Seed | DI_Scenario | Gamma | TC_Scale | TC_Ref | LB_optimal | Fm_Best_LB | Best_Uniform | Floor_Amount | Floor_Amount_pct | Proven_optimal | Corrections | Over_0.25pct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| exp_gamma | s2b | 3 | HD | 75 | 1.00 | 2.83-5.66-11.3 | 144,667 | 152,256 | fm2 | 7,589 | 4.98 | no | lb_recalc | yes |
| exp_base | base | 41 | Mixed | 10 | 1.00 | 2.83-5.66-11.3 | 79,873 | 82,661 | fm1 | 2,788 | 3.37 | no |  | yes |
| exp_base | base | 41 | HD | 10 | 1.00 | 2.83-5.66-11.3 | 86,511 | 89,384 | fm1 | 2,873 | 3.21 | no |  | yes |
| exp_cost | base | 41 | MD | 10 | 0.50 | 2.83-5.66-11.3 | 89,165 | 91,613 | fm1 | 2,449 | 2.67 | no |  | yes |
| exp_gamma | s2b | 7 | HD | 60 | 1.00 | 2.83-5.66-11.3 | 159,215 | 163,564 | fm1 | 4,349 | 2.66 | no | lb_recalc | yes |
| exp_gamma | s2b | 7 | HD | 45 | 1.00 | 2.83-5.66-11.3 | 179,080 | 183,427 | fm1 | 4,347 | 2.37 | no | lb_recalc | yes |
| exp_gamma | s2b | 9 | LD | 45 | 1.00 | 2.83-5.66-11.3 | 180,123 | 183,948 | fm0 | 3,825 | 2.08 | no |  | yes |
| exp_base | base | 41 | MD | 10 | 1.00 | 2.83-5.66-11.3 | 82,689 | 84,299 | fm1 | 1,610 | 1.91 | no |  | yes |
| exp_gamma | s2b | 9 | LD | 15 | 1.00 | 2.83-5.66-11.3 | 223,749 | 227,657 | fm0 | 3,908 | 1.72 | no | lb_recalc | yes |
| exp_lowprem | base | 7 | HD | 10 | 1.00 | 2.83-3.4-5.94 | 92,795 | 94,401 | fm2 | 1,606 | 1.70 | no |  | yes |
| exp_cost | base | 7 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 91,797 | 93,375 | fm2 | 1,578 | 1.69 | no |  | yes |
| exp_cost | base | 41 | Mixed | 10 | 0.50 | 2.83-5.66-11.3 | 88,830 | 90,175 | fm1 | 1,345 | 1.49 | no |  | yes |
| exp_cost | base | 16 | Mixed | 10 | 0.50 | 2.83-5.66-11.3 | 90,412 | 91,637 | fm2 | 1,225 | 1.34 | no |  | yes |
| exp_lowprem | base | 1 | HD | 10 | 1.00 | 2.83-3.4-5.94 | 74,254 | 75,154 | fm2 | 900 | 1.20 | no |  | yes |
| exp_base | base | 37 | HD | 10 | 1.00 | 2.83-5.66-11.3 | 86,161 | 87,152 | fm2 | 992 | 1.14 | no |  | yes |
| exp_cost | base | 37 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 102,648 | 103,707 | fm2 | 1,059 | 1.02 | no |  | yes |
| exp_cost | base | 41 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 97,204 | 98,172 | fm2 | 968 | 0.99 | no |  | yes |
| exp_lowprem | base | 9 | MD | 10 | 1.00 | 2.83-3.4-5.94 | 99,495 | 100,443 | fm2 | 948 | 0.94 | no |  | yes |
| exp_cost | base | 16 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 110,945 | 111,985 | fm2 | 1,040 | 0.93 | no |  | yes |
| exp_gamma | s2b | 7 | HD | 30 | 1.00 | 2.83-5.66-11.3 | 205,904 | 207,800 | fm1 | 1,896 | 0.91 | no | lb_recalc | yes |
| exp_cost | base | 34 | MD | 10 | 0.50 | 2.83-5.66-11.3 | 88,743 | 89,422 | fm2 | 679 | 0.76 | no |  | yes |
| exp_gamma | s2b | 1 | HD | 15 | 1.00 | 2.83-5.66-11.3 | 222,105 | 223,617 | fm1 | 1,512 | 0.68 | no |  | yes |
| exp_gamma | s2b | 9 | LD | 30 | 1.00 | 2.83-5.66-11.3 | 202,376 | 203,739 | fm0 | 1,363 | 0.67 | no | lb_recalc | yes |
| exp_cost | base | 33 | MD | 10 | 0.50 | 2.83-5.66-11.3 | 72,490 | 72,874 | fm2 | 384 | 0.53 | no |  | yes |
| exp_gamma | s2b | 7 | HD | 75 | 1.00 | 2.83-5.66-11.3 | 141,727 | 142,347 | fm1 | 620 | 0.44 | no | lb_recalc | yes |
| exp_cost | base | 41 | HD | 10 | 1.50 | 2.83-5.66-11.3 | 80,942 | 81,269 | fm1 | 327 | 0.40 | no |  | yes |
| exp_cost | base | 27 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 94,328 | 94,571 | fm2 | 243 | 0.26 | no |  | yes |
| exp_cost | base | 34 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 112,079 | 112,346 | fm2 | 267 | 0.24 | no |  | no |
| exp_cost | base | 33 | Mixed | 10 | 0.50 | 2.83-5.66-11.3 | 75,029 | 75,198 | fm2 | 168 | 0.22 | no |  | no |
| exp_gamma | s2b | 3 | HD | 30 | 1.00 | 2.83-5.66-11.3 | 210,980 | 211,401 | fm2 | 421 | 0.20 | no | rerun | no |
| exp_cost | base | 6 | MD | 10 | 2.00 | 2.83-5.66-11.3 | 66,487 | 66,550 | fm1 | 62 | 0.09 | yes |  | no |
| exp_cost | base | 26 | LD | 10 | 2.00 | 2.83-5.66-11.3 | 55,042 | 55,085 | fm0 | 43 | 0.08 | yes |  | no |
| exp_cost | base | 35 | MD | 10 | 0.50 | 2.83-5.66-11.3 | 82,752 | 82,773 | fm2 | 21 | 0.03 | yes |  | no |
| exp_cost | base | 3 | Mixed | 10 | 0.50 | 2.83-5.66-11.3 | 71,545 | 71,555 | fm2 | 10 | 0.01 | yes |  | no |
| exp_gamma | s2b | 4 | Mixed | 15 | 1.00 | 2.83-5.66-11.3 | 227,975 | 227,990 | fm0 | 15 | 0.01 | no |  | no |
| exp_base | base | 21 | LD | 10 | 1.00 | 2.83-5.66-11.3 | 79,533 | 79,536 | fm0 | 3 | 0.00 | yes |  | no |
| exp_cost | base | 26 | LD | 10 | 1.50 | 2.83-5.66-11.3 | 58,272 | 58,274 | fm0 | 2 | 0.00 | yes |  | no |
| exp_cost | base | 10 | HD | 10 | 0.50 | 2.83-5.66-11.3 | 80,666 | 80,666 | fm2 | 0 | 0.00 | yes |  | no |

## V4 Instances with UB_optimal < Fm_Best_LB

Scope: All instances with UB_optimal < Fm_Best_LB.

| Group | Instance | Seed | DI_Scenario | Gamma | TC_Scale | TC_Ref | UB_optimal | LB_optimal | Fm_Best_LB | Best_Uniform | Opt_UB | Shortfall | Shortfall_pct | Proven_optimal | Corrections |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| exp_base | base | 24 | LD | 10 | 1.00 | 2.83-5.66-11.3 | 64,397 | 64,418 | 64,418 | fm0 | 64,418 | 21 | 0.03 | yes |  |
| exp_cost | base | 24 | LD | 10 | 1.50 | 2.83-5.66-11.3 | 60,475 | 60,483 | 60,483 | fm0 | 60,483 | 8 | 0.01 | yes |  |
| exp_cost | base | 44 | LD | 10 | 2.00 | 2.83-5.66-11.3 | 58,795 | 58,795 | 58,795 | fm0 | 58,795 | 0 | 0.00 | yes |  |
| exp_cost | base | 46 | LD | 10 | 0.50 | 2.83-5.66-11.3 | 70,068 | 70,068 | 70,068 | fm0 | 70,068 | 0 | 0.00 | yes |  |
| exp_cost | base | 43 | LD | 10 | 0.50 | 2.83-5.66-11.3 | 68,635 | 68,635 | 68,635 | fm0 | 68,635 | 0 | 0.00 | yes |  |
| exp_cost | base | 44 | Mixed | 10 | 1.50 | 2.83-5.66-11.3 | 61,772 | 61,772 | 61,772 | fm0 | 61,772 | 0 | 0.00 | yes |  |
| exp_cost | base | 44 | MD | 10 | 2.00 | 2.83-5.66-11.3 | 58,795 | 58,795 | 58,795 | fm0 | 58,795 | 0 | 0.00 | yes |  |
| exp_cost | base | 44 | LD | 10 | 1.50 | 2.83-5.66-11.3 | 61,772 | 61,772 | 61,772 | fm0 | 61,772 | 0 | 0.00 | yes |  |
| exp_cost | base | 44 | MD | 10 | 1.50 | 2.83-5.66-11.3 | 61,772 | 61,772 | 61,772 | fm0 | 61,772 | 0 | 0.00 | yes |  |
| exp_cost | base | 44 | Mixed | 10 | 2.00 | 2.83-5.66-11.3 | 58,795 | 58,795 | 58,795 | fm0 | 58,795 | 0 | 0.00 | yes |  |
| exp_base | base | 43 | LD | 10 | 1.00 | 2.83-5.66-11.3 | 65,439 | 65,439 | 65,439 | fm0 | 65,439 | 0 | 0.00 | yes |  |
