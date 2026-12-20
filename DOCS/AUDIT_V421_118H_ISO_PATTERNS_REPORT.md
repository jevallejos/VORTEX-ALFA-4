# VORTEX-ALFA-4.2.1 118.6h K=0 Forensic Audit [EMPIRICAL_REAL_118H] [DIAGNOSTIC_K0_CAUSAL] [MANSKI_CENSORED_BOUNDS]

## 1. Integrity, Dual Zero-Peeking Firewall & 168h Disk Projection `[EMPIRICAL_REAL_118H]`
- Run `v4_run_1797297307911698424` | UTC `12-15 01:16..12-19 23:58` | Pulses `1..7123` (`118.70h`, 98h `p=5890`/`98.15h`)
- Integrity: ports=`44/44`, `max_abs_drift_e8=0`, `state=0`, `open=0`, `tr=0`, `gaps=0`, `corrupt=0`, `echo0=0`, `fut_drop=0`, `non_fin=0`
- Firewall: `k_budget_spent=0`, `thresholds_proposed=[]`, `m_cum_research_untouched=399`, `track_a_p=4320`, `track_b_p=5890`, `dual_zero_peeking_pass=True`
- MarketCov: mid=100.0%/mar=100.0%/ind=100.0%/bid=100.0%/ask=100.0%/vol=100.0%/haw=100.0% | Feeder: `healthy=7122`, `reconn=38`, `gaps>90s=0`
- Disk168h: `98h=600.10MiB`, `118h=698.51MiB`, `lin168=988.61MiB`, `rate=4.79MiB/h`, `marg168=934.60MiB` | KindsMiB: events=258.6, latest_state=0.2, market_1m=92.7, open_snap_15m=40.8, regime_1m=232.7, trades=73.6

## 2. 11-Arm Scoreboard (`98h->118.6h`), Scale Matrix & EDEN/Side Splits `[EMPIRICAL_REAL_118H]`
|Arm|W0$|Eq98$|Eq118$|dEq$|dEq%|d98->118$|Real$|uPnL$|VLock$|Tr(d)|Lq(d)|Fl(d)|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|M1_Ref|3300.00|2760.66|2769.68|-530.32|-16.07%|9.01|-427.57|-102.75|31.85|8329(+958)|0(+0)|0(+0)|
|M1_CycleV1|3300.00|2510.44|2501.27|-798.73|-24.20%|-9.16|-554.76|-243.97|0.00|5850(+589)|40(+5)|3(+0)|
|M1_CycleV2|3300.00|2622.52|2541.63|-758.37|-22.98%|-80.89|-520.33|-238.04|17.67|5927(+644)|40(+5)|4(+1)|
|M1_FortressV3|3300.00|2883.09|2751.74|-548.26|-16.61%|-131.34|-305.24|-243.02|0.00|4828(+783)|34(+8)|3(+3)|
|M3_Ref|3300.00|3080.42|3059.96|-240.04|-7.27%|-20.46|-50.78|-189.26|0.00|1415(+102)|0(+0)|0(+0)|
|M3_CycleV1|3300.00|3059.25|3066.24|-233.76|-7.08%|6.98|244.49|-478.25|0.00|1245(+75)|0(+0)|0(+0)|
|M3_CycleV2|3300.00|3059.25|3066.24|-233.76|-7.08%|6.98|244.49|-478.25|0.00|1245(+75)|0(+0)|0(+0)|
|M4_Ref|3300.00|2884.87|2859.81|-440.19|-13.34%|-25.06|-296.07|-144.12|60.65|6617(+687)|0(+0)|0(+0)|
|M4_CycleV1|3300.00|2555.27|2604.36|-695.64|-21.08%|49.10|-304.48|-391.16|0.00|4344(+618)|25(+4)|0(+0)|
|M4_CycleV2|3300.00|2555.27|2604.36|-695.64|-21.08%|49.10|-304.48|-391.16|0.00|4344(+618)|25(+4)|0(+0)|
|M4_FortressV3|3300.00|2711.63|2629.22|-670.78|-20.33%|-82.41|-345.39|-325.38|0.00|3527(+627)|19(+5)|0(+0)|
|All-11|36300.00|30682.67|30454.52|-5845.48|-16.10%|-228.15|-2620.12|-3225.36|110.18|47671(+5776)|183(+31)|10(+4)|
- ScaleRefWins: `98h->118h` Large8=`7/8->8/8`, Small8=`0/8->0/8`, Tier16=`15/16->14/16`, LargeNonRefWins=`['M3_CycleV1:Tier2000', 'M3_CycleV2:Tier2000']`
|Cohort|Scale|Eq98$|Eq118$|dEq118%|d98->118$|
|---|---|---|---|---|---|
|F3|Small|485.58|462.78|-22.87%|-22.80|
|F3|Large|5109.14|4918.19|-18.03%|-190.96|
|CycleV1|Small|726.48|725.83|-19.35%|-0.65|
|CycleV1|Large|7398.48|7446.04|-17.27%|47.56|
|CycleV2|Small|726.48|725.83|-19.35%|-0.65|
|CycleV2|Large|7510.57|7486.40|-16.82%|-24.17|
|Ref|Small|563.62|564.59|-37.27%|0.97|
|Ref|Large|8162.33|8124.86|-9.72%|-37.47|
|M1Ref_M4Ref|Small|293.98|293.32|-51.11%|-0.66|
|M1Ref_M4Ref|Large|5351.56|5336.17|-11.06%|-15.39|
|F3-(M1Ref+M4Ref)|d98$|d118$|d(98->118)$|M1d118$|M4d118$|
|---|---|---|---|---|---|
|Tier100|57.04|49.26|-7.78|23.28|25.98|
|Tier200|134.56|120.20|-14.36|68.35|51.85|
|Tier1000|-90.53|-194.59|-104.06|-64.87|-129.72|
|Tier2000|-151.88|-223.39|-71.51|-44.69|-178.70|
|Small|191.60|169.46|-22.14|91.63|77.83|
|Large|-242.41|-417.98|-175.57|-109.56|-308.42|
|All|-50.82|-248.53|-197.71|-17.94|-230.59|
|EDEN_Split|EdMTM$|EdTr/Lq|ExMTM$|ExTr/Lq|dEdMTM$|dEdLq|dExMTM$|dExLq|Dr|
|---|---|---|---|---|---|---|---|---|---|
|All-11|-1576.43|16607/78|-4269.05|31064/105|403.60|+2|-631.75|+29|0|
|F3|-222.62|2456/17|-996.41|5899/36|-6.72|+2|-207.04|+11|0|
|CycleV1|-495.15|3993/31|-1232.98|7446/34|191.08|+0|-144.16|+9|0|
|CycleV2|-390.39|4007/30|-1297.38|7509/35|173.65|+0|-198.46|+9|0|
|Ref|-468.27|6151/0|-742.27|10210/0|45.59|+0|-82.09|+0|0|
|M3|0.00|0/0|-707.57|3905/0|0.00|+0|-6.49|+0|0|
|Side_Split|L_MTM$|L_Tr/Lq|S_MTM$|S_Tr/Lq|dL_MTM$|dLLq|dS_MTM$|dSLq|Dr|
|---|---|---|---|---|---|---|---|---|---|
|All-11|1990.01|25603/37|-7835.49|22068/146|483.02|+9|-711.17|+22|0|
|F3|650.51|4779/5|-1869.54|3576/48|38.58|+3|-252.34|+10|0|
|CycleV1|543.10|6135/16|-2271.23|5304/49|160.32|+3|-113.41|+6|0|
|CycleV2|542.20|6161/16|-2229.97|5355/49|124.11|+3|-148.92|+6|0|
|Ref|254.20|8528/0|-1464.75|7833/0|160.00|+0|-196.50|+0|0|
|M3|399.30|2212/0|-1106.86|1693/0|59.40|+0|-65.88|+0|0|

## 3. `F3 vs V1` Divergence (`p>5890`) & `CycleFlush` Autopsy `[EMPIRICAL_REAL_118H]`
- ExclusiveLiqs: `F3_excl=7`, `V1_excl=3`, `Shared=6` | `M4_T1000_d98->118=-100.75`
|Fam|Tier|F3Tr/Lq|V1Tr/Lq|ClDiff$|OpMTMDiff$|MargDiff$|TotDiff$|
|---|---|---|---|---|---|---|---|
|M1|Tier100|171/2|97/1|-18.26|9.83|-1.41|-4.69|
|M1|Tier200|165/2|177/1|-36.71|15.25|-13.53|-0.82|
|M1|Tier1000|194/2|102/2|35.80|-19.26|27.50|81.32|
|M1|Tier2000|253/2|213/1|-179.62|-4.66|-134.74|174.66|
|M1|family_total|783/8|589/5|-198.78|1.16|-122.18|250.47|
|M4|Tier100|128/1|110/1|0.67|0.00|-0.10|6.10|
|M4|Tier200|128/1|111/1|1.13|6.14|-5.62|19.34|
|M4|Tier1000|161/2|201/1|-77.42|0.00|-100.75|-107.79|
|M4|Tier2000|210/1|196/1|5.30|59.51|-25.04|107.21|
|M4|family_total|627/5|618/4|-70.31|65.65|-131.51|24.86|
|ExclArm|Tier|Sym|Side|Pulses|Net$|Fill|CtrExit|MechCause|
|---|---|---|---|---|---|---|---|---|
|M1_FortressV3|Tier100|RIVERUSDT|Long|5876..6124|-6.56|1.00|NONE|counterpart_slot_or_position_occupied|
|M1_FortressV3|Tier100|ENAUSDT|Short|5215..6990|-6.55|1.00|NONE|counterpart_shield_veto:side_cap|
|M1_FortressV3|Tier200|ENAUSDT|Short|5215..6990|-13.10|1.00|NONE|counterpart_shield_veto:side_cap|
|M1_FortressV3|Tier1000|RIVERUSDT|Long|5876..6124|-16.70|0.25|NONE|entry_gating_or_wallet_divergence|
|M1_FortressV3|Tier2000|UNIUSDT|Short|2492..5922|-130.91|1.00|CycleFlushV1|divergent_exit_or_fill_or_sizing|
|M1_FortressV3|Tier2000|EDENUSDT|Short|5959..6205|-14.88|1.00|NONE|counterpart_slot_or_position_occupied|
|M4_FortressV3|Tier1000|EDENUSDT|Short|5971..6205|-66.22|1.00|NONE|counterpart_slot_or_position_occupied|
|M1_CycleV1|Tier100|RIVERUSDT|Long|5888..6595|-4.03|1.00|NONE|counterpart_slot_or_position_occupied|
|M1_CycleV1|Tier1000|RIVERUSDT|Long|5888..6595|-30.65|0.49|NONE|counterpart_slot_or_position_occupied|
|M1_CycleV1|Tier2000|ENAUSDT|Short|5364..7004|-16.84|0.16|PruneAntiStub|divergent_exit_or_fill_or_sizing|
- Flushes: `total=10`, `post_5890=4` | LiqDebt: `accum=$6967.73`, `paid=$1094.59`, `out=$5873.14`, `nz_ports=24`
|FlushArm|Tier|P|>5890|Cyc|LRed$|Gc$|R%|VLock$|DebtPd$|UnlockTrig|Post6hLq|Dr|
|---|---|---|---|---|---|---|---|---|---|---|---|---|
|M1_CycleV2|Tier2000|2197|N|1|54.19|246.48|22.0%|17.67|156.95|prior_take_profit_or_prune|0|0|
|M1_CycleV1|Tier100|3758|N|1|9.56|27.32|35.0%|0.00|17.76|prior_isolated_liq|1|0|
|M1_CycleV2|Tier100|3758|N|1|9.56|27.32|35.0%|0.00|17.76|prior_isolated_liq|1|0|
|M1_CycleV1|Tier200|3815|N|1|14.32|50.14|28.6%|0.00|35.81|prior_isolated_liq|0|0|
|M1_CycleV2|Tier200|3815|N|1|14.32|50.14|28.6%|0.00|35.81|prior_isolated_liq|0|0|
|M1_CycleV1|Tier2000|5300|N|1|143.35|410.03|35.0%|0.00|266.68|prior_isolated_liq|0|0|
|M1_FortressV3|Tier2000|5922|Y|1|66.32|394.49|16.8%|0.00|328.17|prior_isolated_liq|1|0|
|M1_CycleV2|Tier2000|5990|Y|2|94.73|270.91|35.0%|0.00|176.18|prior_isolated_liq|0|0|
|M1_FortressV3|Tier200|6990|Y|1|20.88|59.97|34.8%|0.00|39.08|prior_isolated_liq|0|0|
|M1_FortressV3|Tier100|7036|Y|1|10.96|31.33|35.0%|0.00|20.37|prior_isolated_liq|0|0|

## 4. `183`-Liq Census (`0..118.6h` & `>5890`), Tranches & `n_eff` Clusters `[EMPIRICAL_REAL_118H]`
- `n_eff`: `All-11=20`, `dedup_ex_v2=20`, `F3=15`, `post_98h=4` | `census_drift_e8=0`
|Cohort|Tr|Lq|Lq%|Loss$|Fee$|Fund$|n_eff|Post98(Tr/Lq/$)|
|---|---|---|---|---|---|---|---|---|
|All-11|47671|183|0.38%|6971.80|29.57|-0.93|20|5776/31/1354.46|
|dedup_ex_v2|36155|118|0.33%|4495.28|19.27|-0.25|20|4439/22/894.56|
|F3|8355|53|0.63%|2058.97|9.11|-0.12|15|1410/13/549.92|
|M1_FortressV3|4828|34|0.70%|1041.92|4.68|-0.47|14|783/8/267.38|
|M4_FortressV3|3527|19|0.54%|1017.05|4.43|0.35|6|627/5/282.54|
|CycleV1|11439|65|0.57%|2436.30|10.16|-0.13|18|1282/9/344.64|
|CycleV2|11516|65|0.56%|2476.53|10.30|-0.68|19|1337/9/459.90|
|M3|3905|0|0.00%|0.00|0.00|0.00|0|252/0/0.00|
|Ref|16361|0|0.00%|0.00|0.00|0.00|0|1747/0/0.00|
|Slice|Tr|Lq|Loss$|Post98(Lq/$)|
|---|---|---|---|---|
|Tier100|11164|43|256.04|7/40.82|
|Tier200|11291|45|486.31|7/87.99|
|Tier1000|12099|51|2433.85|10/537.56|
|Tier2000|13117|44|3795.60|7/688.09|
|Long|25603|37|794.86|9/128.22|
|Short|22068|146|6176.94|22/1226.25|
|<=4320|32978|109|4072.41|0/0.00|
|4321..5890|8917|43|1544.93|0/0.00|
|>5890|5776|31|1354.46|31/1354.46|
|1000PEPEUSDT|2049|6|589.56|0/0.00|
|EDENUSDT|16607|78|2711.27|2/81.10|
|ENAUSDT|3422|42|1738.27|18/882.13|
|FILUSDT|882|10|637.40|0/0.00|
|NMRUSDT|987|3|61.03|0/0.00|
|RIVERUSDT|4824|36|948.43|9/128.22|
|STRKUSDT|5661|6|22.82|0/0.00|
|UNIUSDT|1529|2|263.02|2/263.02|
|nEff_ID|UTC|P|Sym|Side|HoldH|P/Tr|F3$|All11$|Post98|
|---|---|---|---|---|---|---|---|---|---|
|NEFF_0001|12-15T05:29|255|EDENUSDT|Short|1.96|2/2|0.00|265.83|N|
|NEFF_0002|12-15T08:44|449|EDENUSDT|Long|0.65|10/10|0.00|331.78|N|
|NEFF_0003|12-16T03:05|1551|EDENUSDT|Long|7.71|12/12|0.00|312.04|N|
|NEFF_0004|12-16T10:21|1986|EDENUSDT|Short|4.38|8/8|0.00|256.98|N|
|NEFF_0005|12-16T17:34|2419|STRKUSDT|Long|28.63|6/6|7.61|22.82|N|
|NEFF_0006|12-16T19:39|2545|EDENUSDT|Short|1.52|14/14|224.13|560.40|N|
|NEFF_0007|12-17T13:14|3599|RIVERUSDT|Short|14.36|10/10|38.94|151.43|N|
|NEFF_0008|12-17T14:52|3697|ENAUSDT|Short|21.10|24/24|285.38|856.14|N|
|NEFF_0009|12-17T16:49|3815|FILUSDT|Short|22.13|10/10|216.45|637.40|N|
|NEFF_0010|12-17T19:33|3978|RIVERUSDT|Short|3.19|10/10|209.18|616.57|N|
|NEFF_0011|12-17T20:59|4065|NMRUSDT|Short|17.08|3/3|20.34|61.03|N|
|NEFF_0012|12-18T11:09|4914|EDENUSDT|Short|6.08|6/6|11.81|33.78|N|
|NEFF_0013|12-18T15:57|5202|EDENUSDT|Short|1.85|24/24|291.60|869.37|N|
|NEFF_0014|12-18T16:27|5232|RIVERUSDT|Short|1.90|5/5|7.10|29.41|N|
|NEFF_0015|12-19T00:29|5714|1000PEPEUSDT|Short|88.11|6/6|196.52|589.56|N|
|NEFF_0016|12-19T02:51|5856|RIVERUSDT|Short|1.30|2/2|0.00|22.81|N|
|NEFF_0017|12-19T03:57|5922|UNIUSDT|Short|57.17|2/2|130.91|263.02|Y|
|NEFF_0018|12-19T08:40|6205|EDENUSDT|Short|4.00|2/2|81.10|81.10|Y|
|NEFF_0019|12-19T15:10|6595|RIVERUSDT|Long|4.14|9/9|36.38|128.22|Y|
|NEFF_0020|12-19T21:59|7004|ENAUSDT|Short|29.59|18/18|301.53|882.13|Y|

## 5. Six Physical Patterns `P1..P6` `[DIAGNOSTIC_K0_CAUSAL]`
|P1:Coh|Seg|Arch|Tr|nEff|Loss$|Ed/Ex|Bnc100/250/>0|t945p50|Rec500p50|
|---|---|---|---|---|---|---|---|---|---|
|dedup_ex_v2|global|FLASH_CR|27|6|918.38|24/3|23/10/0|1533|-278.0|
|dedup_ex_v2|global|INTRADAY|38|8|1321.81|24/14|26/12/0|3067|-321.0|
|dedup_ex_v2|global|OVERNIGH|48|6|1731.14|0/48|31/7/0|35108|-348.0|
|dedup_ex_v2|global|VETERAN_|5|2|523.96|0/5|4/4/0|146659|-47.0|
|dedup_ex_v2|Ex-EDEN|ALL|70|12|2779.34|0/70|42/12/0|n/a|n/a|
|F3|global|FLASH_CR|10|3|305.44|9/1|9/5/0|3976|-215.5|
|F3|global|INTRADAY|15|5|555.85|8/7|10/4/0|3067|-321.0|
|F3|global|OVERNIGH|25|6|870.25|0/25|16/3/0|35108|-348.0|
|F3|global|VETERAN_|3|2|327.43|0/3|2/2/0|146659|-47.0|
|F3|Ex-EDEN|ALL|36|11|1450.34|0/36|20/5/0|n/a|n/a|
|P2:Coh|Axis|Chi2|ASIA(Lq/Tr|OR)|EUROPE|NY|LATE|
|---|---|---|---|---|---|---|
|dedup_ex_v2|entry|57.24|20/13184(0.35)|14/7626(0.50)|78/12064(3.91)|6/3281(0.54)|
|dedup_ex_v2|close|49.11|17/13040(0.30)|15/7734(0.53)|73/12020(3.27)|13/3361(1.21)|
|F3|entry|39.76|8/3188(0.29)|4/1617(0.34)|38/2640(5.55)|3/910(0.49)|
|F3|close|36.35|6/3156(0.21)|4/1626(0.34)|36/2635(4.65)|7/938(1.20)|
|P3/P4/P6|Seg|nEff|Beta(n/$)|Idio(n/$)|Aft<=6h|Aft<=12h|Cascades|RefPrune(Hit/Tot|$)|
|---|---|---|---|---|---|---|---|---|
|dedup_ex_v2|global|20|12/3714.37|8/780.91|1/580.49|4/1452.43|3w/10e/2662.06|157/292(-1698.11)|
|dedup_ex_v2|EDEN|8|2/1028.74|6/687.20|1/580.49|2/1028.74|0w/0e/0.00|81/144(-778.28)|
|dedup_ex_v2|Ex-EDEN|12|10/2685.63|2/93.70|0/0.00|2/423.69|2w/8e/2063.32|76/148(-919.83)|
|F3|global|15|12/1929.68|3/129.29|1/291.60|2/500.77|3w/9e/1396.42|105/292(-1175.79)|
|F3|EDEN|4|2/515.72|2/92.90|1/291.60|1/291.60|0w/0e/0.00|31/144(-265.35)|
|F3|Ex-EDEN|11|10/1413.96|1/36.38|0/0.00|1/209.18|2w/7e/1097.72|74/148(-910.44)|
|P5:Coh|Seg|Feat|H1/H2_AUC|H1/H2_dMed|Stab|
|---|---|---|---|---|---|
|dedup_ex_v2|global|fill_ratio|0.623/0.583|0.09/0.12|STABLE_POS|
|dedup_ex_v2|global|partial_fills|0.507/0.604|0.27/1.41|STABLE_POS|
|dedup_ex_v2|global|tick_bps|0.558/0.837|0.13/0.21|STABLE_POS|
|dedup_ex_v2|global|spread_byb|0.448/0.779|0.15/0.99|SIGN_FLIP|
|dedup_ex_v2|global|score_3f|0.479/0.174|-0.02/-1.04|STABLE_NEG|
|dedup_ex_v2|global|u_bin_bps|0.497/0.268|-1.54/-3.12|STABLE_NEG|
|dedup_ex_v2|Ex-EDEN|fill_ratio|0.281/0.564|-0.56/0.16|SIGN_FLIP|
|dedup_ex_v2|Ex-EDEN|partial_fills|0.740/0.586|2.00/1.21|STABLE_POS|
|dedup_ex_v2|Ex-EDEN|tick_bps|0.013/0.875|-0.25/0.22|SIGN_FLIP|
|dedup_ex_v2|Ex-EDEN|spread_byb|0.010/0.812|-0.30/0.89|SIGN_FLIP|
|dedup_ex_v2|Ex-EDEN|score_3f|0.590/0.180|0.01/-1.05|SIGN_FLIP|
|dedup_ex_v2|Ex-EDEN|u_bin_bps|0.933/0.316|2.00/-2.58|SIGN_FLIP|
|F3|global|fill_ratio|0.639/0.608|0.01/0.13|STABLE_POS|
|F3|global|partial_fills|0.676/0.602|6.29/1.63|STABLE_POS|
|F3|global|tick_bps|0.715/0.848|0.08/0.20|STABLE_POS|
|F3|global|spread_byb|0.495/0.809|0.20/0.91|SIGN_FLIP|
|F3|global|score_3f|0.342/0.144|-0.06/-1.04|STABLE_NEG|
|F3|global|u_bin_bps|0.348/0.250|-1.12/-3.18|STABLE_NEG|
|F3|Ex-EDEN|fill_ratio|0.304/0.597|-0.56/0.17|SIGN_FLIP|
|F3|Ex-EDEN|partial_fills|0.745/0.579|2.00/1.50|STABLE_POS|
|F3|Ex-EDEN|tick_bps|0.013/0.890|-0.24/0.23|SIGN_FLIP|
|F3|Ex-EDEN|spread_byb|0.013/0.850|-0.26/0.99|SIGN_FLIP|
|F3|Ex-EDEN|score_3f|0.556/0.150|0.01/-1.05|SIGN_FLIP|
|F3|Ex-EDEN|u_bin_bps|0.925/0.305|1.90/-2.60|SIGN_FLIP|

## 6. Survivors vs Casualties, Manski Ladder `[MANSKI_CENSORED_BOUNDS]`, `1Hz` Micro, Open Tail & Provenance
- H43-03 (`BE=47.86%`): Cycle_Fortress_500_global=18.2..34.1%(RESOLVED_BELOW_BE), Cycle_Fortress_945_global=42.6..63.0%(CENSORED_STRADDLES_BE), F3_500_global=20.4..33.5%(RESOLVED_BELOW_BE), F3_945_global=46.5..60.5%(CENSORED_STRADDLES_BE)
|Ladder|Sc|LvlBp|Cross|Liq|TP|Open|ManskiP(Liq)|t2LiqP50m|
|---|---|---|---|---|---|---|---|---|
|F3|global|200|653|53|443|39|8.1..14.1%|846.3|
|F3|global|500|260|53|136|34|20.4..33.5%|668.9|
|F3|global|945|114|53|32|16|46.5..60.5%|334.1|
|F3|global|1500|79|53|10|11|67.1..81.0%|43.5|
|F3|ex_eden|200|436|36|295|34|8.3..16.1%|1264.9|
|F3|ex_eden|500|190|36|107|29|18.9..34.2%|1150.7|
|F3|ex_eden|945|84|36|25|14|42.9..59.5%|649.9|
|F3|ex_eden|1500|62|36|10|11|58.1..75.8%|46.5|
|Cycle_Fortress|global|200|2566|183|1855|181|7.1..14.2%|460.2|
|Cycle_Fortress|global|500|1007|183|557|160|18.2..34.1%|412.7|
|Cycle_Fortress|global|945|430|183|121|88|42.6..63.0%|334.1|
|Cycle_Fortress|global|1500|292|183|45|55|62.7..81.5%|42.0|
|Cycle_Fortress|ex_eden|200|1586|105|1114|162|6.6..16.8%|1264.9|
|Cycle_Fortress|ex_eden|500|674|105|376|141|15.6..36.5%|1150.7|
|Cycle_Fortress|ex_eden|945|273|105|65|76|38.5..66.3%|649.9|
|Cycle_Fortress|ex_eden|1500|192|105|27|53|54.7..82.3%|49.5|
|Z|Coh|Sc|Var|nTP/Lq|p50TP/Lq|AUC|H1/H2|Stab|
|---|---|---|---|---|---|---|---|---|
|945|dedup|gl|t200s|82/118|510.0/699.0|0.558|0.214/0.687|SIGN_FLIP|
|945|dedup|gl|t500s|82/118|4717.0/2498.0|0.421|0.232/0.425|STABLE_NEG|
|945|dedup|gl|t945s|82/118|21058.0/5548.5|0.444|0.335/0.364|STABLE_NEG|
|945|dedup|gl|acc500_945|82/118|12901.0/4610.0|0.461|0.470/0.322|STABLE_NEG|
|945|dedup|gl|rec500|82/118|7.0/-323.0|0.000|0.000/0.000|STABLE_NEG|
|945|dedup|gl|upnl30m|82/118|-217.5/-280.0|0.412|0.228/0.491|STABLE_NEG|
|945|dedup|gl|mfe|82/118|10.6/5.7|0.273|0.203/0.345|STABLE_NEG|
|945|dedup|gl|fundCut|82/118|5.0/4.0|0.337|0.457/0.170|STABLE_NEG|
|945|dedup|gl|holdH|82/118|24.2/7.7|0.340|0.324/0.273|STABLE_NEG|
|945|dedup|ex|t200s|49/70|530.0/925.0|0.743|0.000/0.822|SIGN_FLIP|
|945|dedup|ex|t500s|49/70|11129.0/7750.0|0.479|0.182/0.455|STABLE_NEG|
|945|dedup|ex|t945s|49/70|25958.0/35108.0|0.512|0.182/0.341|STABLE_NEG|
|945|dedup|ex|acc500_945|49/70|14566.0/20413.5|0.520|0.182/0.336|STABLE_NEG|
|945|dedup|ex|rec500|49/70|4.0/-348.0|0.000|0.000/0.000|STABLE_NEG|
|945|dedup|ex|upnl30m|49/70|-225.0/-181.5|0.518|0.000/0.660|SIGN_FLIP|
|945|dedup|ex|mfe|49/70|6.4/5.2|0.309|0.455/0.351|STABLE_NEG|
|945|dedup|ex|fundCut|49/70|7.0/5.0|0.360|0.636/0.234|SIGN_FLIP|
|945|dedup|ex|holdH|49/70|31.9/21.3|0.251|0.455/0.200|STABLE_NEG|
|945|F3|gl|t200s|32/53|541.0/749.0|0.575|0.077/0.677|SIGN_FLIP|
|945|F3|gl|t500s|32/53|7112.0/3215.0|0.360|0.077/0.360|STABLE_NEG|
|945|F3|gl|t945s|32/53|31474.0/6761.0|0.383|0.308/0.269|STABLE_NEG|
|945|F3|gl|acc500_945|32/53|25367.0/4612.0|0.402|0.582/0.215|SIGN_FLIP|
|945|F3|gl|rec500|32/53|4.0/-325.0|0.000|0.000/0.000|STABLE_NEG|
|945|F3|gl|upnl30m|32/53|-228.0/-229.0|0.450|0.242/0.481|STABLE_NEG|
|945|F3|gl|mfe|32/53|6.6/5.7|0.323|0.275/0.364|STABLE_NEG|
|945|F3|gl|fundCut|32/53|8.0/4.0|0.254|0.198/0.166|STABLE_NEG|
|945|F3|gl|holdH|32/53|29.3/14.4|0.223|0.154/0.167|STABLE_NEG|
|945|F3|ex|t200s|25/36|399.0/925.0|0.740|0.000/0.820|SIGN_FLIP|
|945|F3|ex|t500s|25/36|11129.0/7750.0|0.434|0.000/0.436|STABLE_NEG|
|945|F3|ex|t945s|25/36|39599.0/35108.0|0.432|0.000/0.294|STABLE_NEG|
|945|F3|ex|acc500_945|25/36|25367.0/20413.5|0.438|0.000/0.287|STABLE_NEG|
|945|F3|ex|rec500|25/36|4.0/-359.5|0.000|0.000/0.000|STABLE_NEG|
|945|F3|ex|upnl30m|25/36|-225.0/-181.0|0.576|0.000/0.658|SIGN_FLIP|
|945|F3|ex|mfe|25/36|6.4/5.2|0.340|0.556/0.353|SIGN_FLIP|
|945|F3|ex|fundCut|25/36|8.0/5.0|0.298|0.556/0.230|SIGN_FLIP|
|945|F3|ex|holdH|25/36|33.3/21.3|0.189|0.333/0.191|STABLE_NEG|
|1500|dedup|gl|t200s|33/118|510.0/699.0|0.621|0.305/0.635|SIGN_FLIP|
|1500|dedup|gl|t500s|33/118|4717.0/2498.0|0.517|0.350/0.422|STABLE_NEG|
|1500|dedup|gl|t945s|33/118|8051.0/5548.5|0.490|0.327/0.366|STABLE_NEG|
|1500|dedup|gl|acc500_945|33/118|3606.0/4610.0|0.533|0.507/0.427|SIGN_FLIP|
|1500|dedup|gl|rec500|33/118|7.0/-323.0|0.000|0.000/0.000|STABLE_NEG|
|1500|dedup|gl|upnl30m|33/118|-231.0/-280.0|0.391|0.067/0.558|SIGN_FLIP|
|1500|dedup|gl|mfe|33/118|17.8/5.7|0.164|0.040/0.338|STABLE_NEG|
|1500|dedup|gl|fundCut|33/118|8.0/4.0|0.352|0.438/0.153|STABLE_NEG|
|1500|dedup|gl|holdH|33/118|33.3/7.7|0.370|0.365/0.216|STABLE_NEG|
|1500|F3|gl|t200s|10/53|541.0/749.0|0.560|0.000/0.536|SIGN_FLIP|
|1500|F3|gl|t500s|10/53|11129.0/3215.0|0.308|0.000/0.272|STABLE_NEG|
|1500|F3|gl|t945s|10/53|38358.0/6761.0|0.309|0.000/0.217|STABLE_NEG|
|1500|F3|gl|acc500_945|10/53|25367.0/4612.0|0.423|0.714/0.304|SIGN_FLIP|
|1500|F3|gl|rec500|10/53|4.0/-325.0|0.000|0.000/0.000|STABLE_NEG|
|1500|F3|gl|upnl30m|10/53|-231.0/-229.0|0.468|0.000/0.493|STABLE_NEG|
|1500|F3|gl|mfe|10/53|6.6/5.7|0.285|0.000/0.446|STABLE_NEG|
|1500|F3|gl|fundCut|10/53|19.5/4.0|0.015|0.000/0.000|STABLE_NEG|
|1500|F3|gl|holdH|10/53|76.1/14.4|0.045|0.000/0.043|STABLE_NEG|
- 1Hz Blackbox (`src=pulse_le_split_in_118`): `tot=368(+53)`, `near10%=284(+37)`, `iso_liq=84(+16)`, `unmatched=0`, `future_dropped=0` | Near10%: `All={'LED_TO_LIQ': 84, 'SURVIVED_TP': 61, 'OTHER_CLOSED': 95, 'STILL_OPEN': 44, 'UNMATCHED': 0}`, `EDEN={'LED_TO_LIQ': 33, 'SURVIVED_TP': 29, 'OTHER_CLOSED': 45, 'STILL_OPEN': 7, 'UNMATCHED': 0}`, `ExEDEN={'LED_TO_LIQ': 51, 'SURVIVED_TP': 32, 'OTHER_CLOSED': 50, 'STILL_OPEN': 37, 'UNMATCHED': 0}`
|1Hz_Sc|Var|p50TP/Lq|AUC|H1/H2|Stab|
|---|---|---|---|---|---|
|gl|dMid60|71.49/103.82|0.581|0.519/0.715|STABLE_POS|
|gl|dMid10|46.92/66.04|0.613|0.565/0.687|STABLE_POS|
|gl|acc15s|51.39/53.73|0.515|0.466/0.585|SIGN_FLIP|
|gl|basisAdv|-23.66/-18.48|0.557|0.557/0.605|STABLE_POS|
|gl|basisRaw|10.63/-9.85|0.412|0.496/0.291|STABLE_NEG|
|gl|sprExp|1.14/1.05|0.399|0.450/0.382|STABLE_NEG|
|gl|imbRaw|0.24/0.60|0.627|0.668/0.608|STABLE_POS|
|gl|imbAdv|0.29/0.64|0.670|0.669/0.682|STABLE_POS|
|gl|advTickR|0.42/0.51|0.627|0.502/0.793|STABLE_POS|
|gl|advRunR|0.07/0.08|0.557|0.469/0.725|SIGN_FLIP|
|ex|dMid60|71.49/53.68|0.419|0.101/0.621|SIGN_FLIP|
|ex|dMid10|36.48/26.99|0.477|0.277/0.616|SIGN_FLIP|
|ex|acc15s|40.49/30.15|0.418|0.205/0.554|SIGN_FLIP|
|ex|basisAdv|-23.65/-14.90|0.646|0.795/0.540|STABLE_POS|
|ex|basisRaw|10.22/-8.83|0.341|0.359/0.384|STABLE_NEG|
|ex|sprExp|1.22/1.00|0.203|0.149/0.415|STABLE_NEG|
|ex|imbRaw|0.40/0.62|0.628|0.728/0.580|STABLE_POS|
|ex|imbAdv|-0.71/0.62|0.762|0.717/0.835|STABLE_POS|
|ex|advTickR|0.42/0.46|0.617|0.408/0.576|SIGN_FLIP|
|ex|advRunR|0.07/0.07|0.540|0.455/0.643|SIGN_FLIP|
- OpenTail(`<12% DLiq`): `tot=96(L=10/S=86, d98=-37)`, `uPnL=$-2236.94(d98=$1069.52)`, `F3=17($-328.84)`, `M3=33($-1035.67)` | `M3_LINKUSDT=12(lt12=8, minDLiq=2.62%, uPnL=$-347.52)`
|Top5TailSym|Side|N(F3/M3)|MinDLiq%|uPnL$|
|---|---|---|---|---|
|LINKUSDT|Short|8(F3:0/M3:8)|2.62|-288.28|
|AAVEUSDT|Short|8(F3:2/M3:0)|3.73|-244.28|
|NEARUSDT|Short|20(F3:4/M3:8)|4.78|-588.94|
|ALGOUSDT|Short|15(F3:5/M3:0)|5.67|-235.96|
|SOLUSDT|Short|4(F3:0/M3:4)|7.46|-191.01|
|SpotlightSym|<12/All|MinDLiq%|AlluPnL$|F3(n/$)|M3(n/$)|
|---|---|---|---|---|---|
|LINKUSDT|8/26|2.62|-525.16|4/-66.24|12/-347.52|
|AAVEUSDT|8/12|3.73|-250.08|2/-14.91|0/0.00|
|NEARUSDT|20/20|4.78|-588.94|4/-117.79|8/-235.58|
|SOLUSDT|4/13|7.46|-244.43|0/0.00|12/-241.86|
|DOTUSDT|4/12|8.79|-202.25|2/-4.50|4/-184.26|
|H1/H2_Synthesis|Coh|STABLE_POS|STABLE_NEG|SIGN_FLIP|
|---|---|---|---|---|
|P5_Exec_gl|dedup|3: tick_bps(0.56->0.84), fill_ratio(0.62->0.58), partial_fills(0.51->0.60)|2: score_3f(0.48->0.17), u_bin_bps(0.50->0.27)|1: spread_byb(0.45->0.78)|
|P5_Exec_gl|F3|3: tick_bps(0.71->0.85), partial_fills(0.68->0.60), fill_ratio(0.64->0.61)|2: score_3f(0.34->0.14), u_bin_bps(0.35->0.25)|1: spread_byb(0.49->0.81)|
|P5_Exec_ex|dedup|1: partial_fills(0.74->0.59)|0: -|5: spread_byb(0.01->0.81), tick_bps(0.01->0.88), u_bin_bps(0.93->0.32), score_3f(0.59->0.18), fill_ratio(0.28->0.56)|
|P5_Exec_ex|F3|1: partial_fills(0.74->0.58)|0: -|5: spread_byb(0.01->0.85), tick_bps(0.01->0.89), u_bin_bps(0.92->0.31), score_3f(0.56->0.15), fill_ratio(0.30->0.60)|
|D945_gl|dedup|0: -|8: rec500(0.00->0.00), fundCut(0.46->0.17), mfe(0.20->0.35), upnl30m(0.23->0.49), t500s(0.23->0.43), holdH(0.32->0.27), acc500_945(0.47->0.32), t945s(0.33->0.36)|1: t200s(0.21->0.69)|
|D945_gl|F3|0: -|7: rec500(0.00->0.00), t500s(0.08->0.36), holdH(0.15->0.17), fundCut(0.20->0.17), upnl30m(0.24->0.48), t945s(0.31->0.27), mfe(0.27->0.36)|2: t200s(0.08->0.68), acc500_945(0.58->0.22)|
|D945_ex|dedup|0: -|6: rec500(0.00->0.00), acc500_945(0.18->0.34), t500s(0.18->0.46), t945s(0.18->0.34), holdH(0.45->0.20), mfe(0.45->0.35)|3: t200s(0.00->0.82), upnl30m(0.00->0.66), fundCut(0.64->0.23)|
|D945_ex|F3|0: -|5: acc500_945(0.00->0.29), rec500(0.00->0.00), t500s(0.00->0.44), t945s(0.00->0.29), holdH(0.33->0.19)|4: t200s(0.00->0.82), upnl30m(0.00->0.66), fundCut(0.56->0.23), mfe(0.56->0.35)|
|D1500_gl|dedup|0: -|6: rec500(0.00->0.00), mfe(0.04->0.34), fundCut(0.44->0.15), holdH(0.36->0.22), t945s(0.33->0.37), t500s(0.35->0.42)|3: upnl30m(0.07->0.56), t200s(0.30->0.64), acc500_945(0.51->0.43)|
|D1500_gl|F3|0: -|7: fundCut(0.00->0.00), holdH(0.00->0.04), mfe(0.00->0.45), rec500(0.00->0.00), t500s(0.00->0.27), t945s(0.00->0.22), upnl30m(0.00->0.49)|2: t200s(0.00->0.54), acc500_945(0.71->0.30)|
|D1500_ex|dedup|0: -|7: mfe(0.00->0.35), rec500(0.00->0.00), fundCut(0.33->0.06), holdH(0.33->0.12), acc500_945(0.33->0.48), t500s(0.33->0.42), t945s(0.33->0.38)|2: t200s(0.00->0.71), upnl30m(0.00->0.68)|
|D1500_ex|F3|0: -|7: acc500_945(0.00->0.41), fundCut(0.00->0.00), holdH(0.00->0.06), mfe(0.00->0.38), rec500(0.00->0.00), t500s(0.00->0.37), t945s(0.00->0.29)|2: t200s(0.00->0.67), upnl30m(0.00->0.67)|
|1Hz_gl|All|6: advTickR(0.50->0.79), dMid60(0.52->0.72), dMid10(0.57->0.69), imbAdv(0.67->0.68), imbRaw(0.67->0.61), basisAdv(0.56->0.61)|2: basisRaw(0.50->0.29), sprExp(0.45->0.38)|2: advRunR(0.47->0.73), acc15s(0.47->0.59)|
|1Hz_ex|All|3: imbAdv(0.72->0.83), basisAdv(0.80->0.54), imbRaw(0.73->0.58)|2: sprExp(0.15->0.42), basisRaw(0.36->0.38)|5: dMid60(0.10->0.62), acc15s(0.20->0.55), dMid10(0.28->0.62), advRunR(0.45->0.64), advTickR(0.41->0.58)|
|Formula|lab_v421_118h_Anchor|
|---|---|
|load_snapshot|loader_118h.py:305|
|_reconcile_open_drag|loader_118h.py:269|
|_load_events|loader_118h.py:229|
|_build_health|mod_a_health_div_flushes.py:30|
|_build_scoreboard|mod_a_health_div_flushes.py:62|
|_build_scale_matrix|mod_a_health_div_flushes.py:100|
|_build_eden_and_side|mod_a_health_div_flushes.py:148|
|_build_f3_v1_div|mod_a_health_div_flushes.py:219|
|_build_flush_autopsy|mod_a_health_div_flushes.py:271|
|compute_auroc_ties|mod_b_iso_census_taxonomy.py:36|
|_cluster_liqs|mod_b_iso_census_taxonomy.py:52|
|_p1_archetypes|mod_b_iso_census_taxonomy.py:129|
|_p2_axis|mod_b_iso_census_taxonomy.py:152|
|_p3_cluster_metrics|mod_b_iso_census_taxonomy.py:178|
|_p4_aftershocks_cascades|mod_b_iso_census_taxonomy.py:211|
|_p5_exec|mod_b_iso_census_taxonomy.py:257|
|_p6_ref_prune|mod_b_iso_census_taxonomy.py:273|
|_auroc_ties|mod_c_survivors_micro_1hz.py:24|
|_quantiles|mod_c_survivors_micro_1hz.py:34|
|_compute_mae_ladder|mod_c_survivors_micro_1hz.py:65|
|_compute_duel|mod_c_survivors_micro_1hz.py:141|
|_bb_features|mod_c_survivors_micro_1hz.py:157|
|_match_blackboxes|mod_c_survivors_micro_1hz.py:210|
|_compute_open_tail|mod_c_survivors_micro_1hz.py:313|
|render_report_md|mod_d_report_118h.py:313|
