use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::json;
use vortex_alfa::application::ablation_hooks::funding_tp_shift_e8;
use vortex_alfa::application::ablation_pruning::PruneRule;
use vortex_alfa::application::ablation_runner::{AblationRunner, AblationSummary};
use vortex_alfa::application::ablation_vault_types::{
    VaultArmSummary, VaultEventRecord, VaultLatestState, VaultRegimeRecord, VaultSummaryAll,
    VaultTradeRecord,
};
use vortex_alfa::domain::arms::m3_sprt_bounded::M3_POLICY;
use vortex_alfa::domain::arms::m5_heavy_variants::M5_HEAVY_REF_POLICY;
use vortex_alfa::domain::arms::universes::{
    build_mask_for_list, M3_11, M5_HEAVY_17, M5_HEAVY_EXTRA_6, ORACLE_SYMBOL,
};
use vortex_alfa::domain::arms::{policy_for, ArmPolicy};
use vortex_alfa::domain::signals::ablation_types::{
    ArmId, CapitalTier, EntrySignal, ExitReason, InstrumentSpecE8, LiveEvent, QueueAbortReason,
    VetoCounts,
};
use vortex_alfa::domain::types::{Side, SCALE_E8};
use vortex_alfa::interfaces::cli::run_cli;

type TestResult = Result<(), Box<dyn Error>>;
const E8: i64 = SCALE_E8 as i64;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const HOUR: i64 = 3600 * SEC;

struct TempDirGuard(PathBuf);
impl TempDirGuard {
    fn new(prefix: &str) -> Result<Self, Box<dyn Error>> {
        let ns = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let p = std::env::temp_dir().join(format!("{prefix}_{}_{}", std::process::id(), ns));
        fs::create_dir_all(&p)?;
        Ok(Self(p))
    }
}
impl Drop for TempDirGuard {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn check(cond: bool, msg: &str) -> TestResult {
    if !cond {
        return Err(msg.into());
    }
    Ok(())
}

fn j(e: LiveEvent) -> String {
    serde_json::to_string(&e).unwrap_or_default()
}

fn ev_spec(t: i64, sym: &str, tick: i64, step: i64) -> LiveEvent {
    LiveEvent::Spec {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        tick_size_e8: tick,
        qty_step_e8: step,
        min_order_qty_e8: step,
        min_notional_e8: 5 * E8,
        funding_interval_mins: 480,
    }
}
fn ev_book(t: i64, sym: &str, bid: i64, ask: i64, bq: i64, aq: i64) -> LiveEvent {
    let d = (ask - bid).max(1);
    LiveEvent::BookL2 {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        bids: vec![[bid, bq], [bid - d, bq]],
        asks: vec![[ask, aq], [ask + d, aq]],
        bid_l5_e8: 0,
        ask_l5_e8: 0,
    }
}
fn ev_trade(t: i64, sym: &str, side: Side, px: i64, qty: i64) -> LiveEvent {
    LiveEvent::Trade {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        side,
        price_e8: px,
        qty_e8: qty,
    }
}
fn ev_obbo(t: i64, sym: &str, bid: i64, ask: i64) -> LiveEvent {
    LiveEvent::OracleBbo {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        bid_e8: bid,
        ask_e8: ask,
        bid_qty_e8: 10 * E8,
        ask_qty_e8: 10 * E8,
    }
}
fn ev_otrade(t: i64, sym: &str, side: Side, px: i64, qty: i64) -> LiveEvent {
    LiveEvent::OracleTrade {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        side,
        price_e8: px,
        qty_e8: qty,
    }
}
fn ev_fund(t: i64, sym: &str, rate: f64, mark_px: i64) -> LiveEvent {
    LiveEvent::FundingTick {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        funding_rate: rate,
        next_funding_ns: t + HOUR,
        mark_price_e8: mark_px,
        index_price_e8: 0,
        is_settlement: true,
        open_interest_e8: None,
    }
}

fn push_m2_steroids_long_cycle(
    evs: &mut Vec<String>,
    t0: i64,
    sym: &str,
    px: i64,
    tk: i64,
    fill_qty: i64,
) -> i64 {
    let (bq0, bq1) = (50 * E8, 200 * E8);
    let jump = (px / 1000).max(10 * tk);
    let ask0 = px + tk;
    let obid = px + (px / 2_000).max(5 * tk);
    evs.extend([
        j(ev_obbo(t0, sym, px, ask0)),
        j(ev_book(t0, sym, px, ask0, bq0, bq0)),
        j(ev_book(t0 + SEC, sym, px + jump, px + jump + tk, bq0, bq0)),
        j(ev_book(t0 + 2 * SEC, sym, px, ask0, bq0, bq0)),
        j(ev_obbo(t0 + 2 * SEC, sym, px, ask0)),
        j(ev_obbo(t0 + 5 * SEC + 5 * MS, sym, obid, obid + tk)),
        j(ev_otrade(
            t0 + 5 * SEC + 10 * MS,
            sym,
            Side::Long,
            obid + tk,
            500 * E8,
        )),
        j(ev_book(t0 + 5 * SEC + 20 * MS, sym, px, ask0, bq1, E8)),
        j(ev_trade(
            t0 + 5 * SEC + 30 * MS,
            sym,
            Side::Short,
            px,
            bq1 + fill_qty,
        )),
        j(ev_book(t0 + 5 * SEC + 40 * MS, sym, px, ask0, bq1, E8)),
        j(ev_fund(t0 + 6 * SEC, sym, 0.0001, px)),
    ]);
    let tp_hit = px + (px / 400).max(30 * tk);
    evs.extend([
        j(ev_obbo(t0 + 8 * SEC, sym, tp_hit, tp_hit + tk)),
        j(ev_book(
            t0 + 8 * SEC + 5 * MS,
            sym,
            tp_hit,
            tp_hit + tk,
            bq0,
            bq0,
        )),
        j(ev_trade(
            t0 + 8 * SEC + 10 * MS,
            sym,
            Side::Long,
            tp_hit + tk,
            bq0 + fill_qty,
        )),
        j(ev_book(t0 + 10 * SEC, sym, tp_hit, tp_hit + tk, bq0, bq0)),
    ]);
    t0 + 11 * SEC
}

fn open_long_pos(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    fill_qty: i64,
    is_full: bool,
) -> Result<i64, Box<dyn Error>> {
    let (bq0, bq1) = (100 * E8, 200 * E8);
    let jump = px + (px / 500).max(200_000);
    run.process_event(&ev_obbo(t0, sym, px, px + 100_000))?;
    run.process_event(&ev_book(t0, sym, px, px + 100_000, bq0, bq0))?;
    run.process_event(&ev_book(t0 + SEC, sym, jump, jump + 100_000, bq0, bq0))?;
    run.process_event(&ev_book(t0 + 2 * SEC, sym, px, px + 100_000, bq0, bq0))?;
    run.process_event(&ev_obbo(t0 + 2 * SEC, sym, px, px + 100_000))?;
    run.process_event(&ev_obbo(
        t0 + 5 * SEC + 5 * MS,
        sym,
        px + 5_000_000,
        px + 6_000_000,
    ))?;
    run.process_event(&ev_otrade(
        t0 + 5 * SEC + 10 * MS,
        sym,
        Side::Long,
        px + 5_500_000,
        50 * E8,
    ))?;
    run.process_event(&ev_book(
        t0 + 5 * SEC + 20 * MS,
        sym,
        px,
        px + 100_000,
        bq1,
        E8,
    ))?;
    run.process_event(&ev_trade(
        t0 + 5 * SEC + 30 * MS,
        sym,
        Side::Short,
        px,
        bq1 + fill_qty,
    ))?;
    if !is_full {
        run.process_event(&ev_obbo(
            t0 + 5 * SEC + 40 * MS,
            sym,
            px - 5_000_000,
            px - 4_000_000,
        ))?;
        run.process_event(&ev_book(
            t0 + 5 * SEC + 50 * MS,
            sym,
            px,
            px + 100_000,
            bq1,
            E8,
        ))?;
        run.process_event(&ev_obbo(t0 + 5 * SEC + 60 * MS, sym, px, px + 100_000))?;
        run.process_event(&ev_book(
            t0 + 5 * SEC + 60 * MS,
            sym,
            px,
            px + 100_000,
            bq1,
            E8,
        ))?;
    } else {
        run.process_event(&ev_book(
            t0 + 5 * SEC + 40 * MS,
            sym,
            px,
            px + 100_000,
            bq1,
            E8,
        ))?;
    }
    Ok(t0 + 5 * SEC + 100 * MS)
}

#[test]
fn m5_heavy_universe_invariants() -> TestResult {
    check(M3_11.len() == 11, "M3_11 len == 11")?;
    check(M5_HEAVY_EXTRA_6.len() == 6, "M5_HEAVY_EXTRA_6 len == 6")?;
    check(M5_HEAVY_17.len() == 17, "M5_HEAVY_17 len == 17")?;
    let uniq: BTreeSet<&str> = M5_HEAVY_17.iter().copied().collect();
    check(
        uniq.len() == 17,
        "M5_HEAVY_17 must contain 17 unique symbols",
    )?;
    check(
        !uniq.contains(ORACLE_SYMBOL),
        "M5_HEAVY_17 must not contain BTCUSDT",
    )?;
    check(
        M5_HEAVY_17[..11] == M3_11 && M5_HEAVY_17[11..] == M5_HEAVY_EXTRA_6,
        "M5_HEAVY_17 must equal M3_11 + M5_HEAVY_EXTRA_6",
    )?;

    // build_mask_for_list must never enable BTCUSDT even if erroneously passed in allowed slice
    let specs: Vec<InstrumentSpecE8> = ["BTCUSDT", "LTCUSDT", "SOLUSDT"]
        .iter()
        .map(|&s| InstrumentSpecE8 {
            symbol: s.to_string(),
            tick_size_e8: 100_000,
            qty_step_e8: 10_000_000,
            min_order_qty_e8: 10_000_000,
            min_notional_e8: 5 * i128::from(E8),
            funding_interval_mins: 480,
        })
        .collect();
    let mask = build_mask_for_list(&specs, &["BTCUSDT", "LTCUSDT"]);
    check(
        !mask.contains(0) && mask.contains(1) && !mask.contains(2) && mask.count() == 1,
        "build_mask_for_list must strictly exclude ORACLE_SYMBOL BTCUSDT",
    )?;
    Ok(())
}

#[test]
fn symbol_mask_strict_disjoint_isolation_20_specs() -> TestResult {
    let dir = TempDirGuard::new("va3_p2_iso20")?;
    let tape_p = dir.0.join("multi20.ndjson");
    let v_dir = dir.0.join("vaults");
    let p_out = dir.0.join("pulses.jsonl");
    let s_out = dir.0.join("summary.json");

    let m3_set: BTreeSet<&str> = M3_11.iter().copied().collect();
    let m5_set: BTreeSet<&str> = M5_HEAVY_17.iter().copied().collect();
    let m5_only: BTreeSet<&str> = m5_set.difference(&m3_set).copied().collect();
    check(
        m5_only.len() == 6 && m3_set.is_subset(&m5_set),
        "M3_11 must be subset of M5_HEAVY_17 with 6 M5_HEAVY_EXTRA_6 exclusives",
    )?;

    let mut all_syms: BTreeSet<&str> = m5_set.clone();
    all_syms.insert(ORACLE_SYMBOL);
    all_syms.insert("ETHUSDT");
    all_syms.insert("BNBUSDT");
    check(
        all_syms.len() == 20,
        "test fixture requires exact 20 specs (<= 24)",
    )?;

    let mut evs = Vec::new();
    for (idx, sym) in all_syms.iter().enumerate() {
        let (tk, st) = if *sym == "LTCUSDT" || *sym == "INJUSDT" {
            (10_000, 10_000_000)
        } else {
            (100_000, 10_000_000)
        };
        evs.push(j(ev_spec((idx as i64) + 1, sym, tk, st)));
    }
    // Seed BTCUSDT oracle + non-oracle book/trade attempts (must never be traded or logged in regime)
    evs.extend([
        j(ev_obbo(SEC, "BTCUSDT", 50_000 * E8, 50_001 * E8)),
        j(ev_otrade(
            SEC + 10 * MS,
            "BTCUSDT",
            Side::Long,
            50_000 * E8,
            10 * E8,
        )),
        j(ev_book(
            SEC + 20 * MS,
            "BTCUSDT",
            50_000 * E8,
            50_001 * E8,
            50 * E8,
            50 * E8,
        )),
        j(ev_trade(
            SEC + 30 * MS,
            "BTCUSDT",
            Side::Long,
            50_001 * E8,
            20 * E8,
        )),
    ]);

    let mut t = 2 * SEC;
    // 1. M5Heavy-exclusive symbol LTCUSDT ($1.00, 1000-coin clip -> only M5Heavy* trades & logs)
    t = push_m2_steroids_long_cycle(&mut evs, t, "LTCUSDT", E8, 10_000, 5_000 * E8);
    // 2. Shared M3_11 symbol SOLUSDT ($100.00 -> M3*, M5Heavy*, M4* trade)
    t = push_m2_steroids_long_cycle(&mut evs, t, "SOLUSDT", 100 * E8, 100_000, 50 * E8);
    // 3. Non-universe symbol ETHUSDT ($100.00 -> ignored by ALL 6 arms)
    t = push_m2_steroids_long_cycle(&mut evs, t, "ETHUSDT", 100 * E8, 100_000, 50 * E8);
    // 4. Second M5Heavy-exclusive symbol INJUSDT ($1.00) + trailing pulses across >30s
    t = push_m2_steroids_long_cycle(&mut evs, t, "INJUSDT", E8, 10_000, 5_000 * E8);
    for sec_off in [35_i64, 70_i64] {
        evs.push(j(ev_book(
            t + sec_off * SEC,
            "LTCUSDT",
            E8 + 30_000,
            E8 + 40_000,
            50 * E8,
            50 * E8,
        )));
        evs.push(j(ev_book(
            t + sec_off * SEC + 10 * MS,
            "SOLUSDT",
            100 * E8 + 300_000,
            100 * E8 + 400_000,
            50 * E8,
            50 * E8,
        )));
    }
    fs::write(&tape_p, evs.join("\n") + "\n")?;

    run_cli([
        "vortex-alfa",
        "paper-live-ablation",
        "--input",
        tape_p.to_str().ok_or("tape")?,
        "--rtt-ms",
        "4.0",
        "--pulse-secs",
        "30",
        "--tiers",
        "64,200,500,1000,2000",
        "--vault-dir",
        v_dir.to_str().ok_or("vdir")?,
        "--out-jsonl",
        p_out.to_str().ok_or("pout")?,
        "--summary-json",
        s_out.to_str().ok_or("sout")?,
    ])?;

    let sum_all: VaultSummaryAll =
        serde_json::from_str(&fs::read_to_string(v_dir.join("summary_all.json"))?)?;
    check(
        sum_all.global_max_abs_drift_e8 == 0
            && sum_all.summary.m_cum_ref == 344
            && sum_all.summary.specs_loaded == 20
            && sum_all.summary.portfolios.len() == 80
            && sum_all.arm_vaults.len() == 16,
        "20-spec 5-tier run must yield 80 portfolios, 16 vaults, m_cum_ref=344, 0 drift",
    )?;
    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(v_dir.join("latest_state.json"))?)?;
    check(
        latest.snapshots.len() == 80 && latest.global_max_abs_drift_e8 == 0,
        "latest_state 80 snaps",
    )?;

    let m5_dir = v_dir.join("M5_Heavy_Ref");
    let m5_sum: VaultArmSummary =
        serde_json::from_str(&fs::read_to_string(m5_dir.join("summary.json"))?)?;
    check(
        m5_sum.tiers.len() == 5 && m5_sum.treasury_tiers.len() == 5 && m5_sum.max_abs_drift_e8 == 0,
        "M5Heavy 5 tiers",
    )?;
    let mut locked_by_tier = BTreeMap::new();
    for tt in &m5_sum.treasury_tiers {
        check(
            tt.treasury_phase != "None",
            "M5Heavy Option A+ treasury active",
        )?;
        locked_by_tier.insert(tt.tier, tt.vault_locked_e8);
    }
    for t_snap in &m5_sum.tiers {
        let vl = *locked_by_tier
            .get(&t_snap.tier)
            .ok_or("missing M5Heavy tier")?;
        check(
            t_snap.wallet_e8 + vl - t_snap.tier.initial_wallet_e8() == t_snap.realized_net_e8
                && t_snap.max_abs_drift_e8 == 0,
            "M5Heavy Option A+ accounting identity failed",
        )?;
    }

    let empty_forbid: BTreeSet<&str> = BTreeSet::new();
    let vaults_spec = [
        ("M3_Ref", "M3Ref", false, &m3_set, &m5_only),
        ("M3_CycleV2", "M3CycleV2", false, &m3_set, &m5_only),
        ("M5_Heavy_Ref", "M5HeavyRef", true, &m5_set, &empty_forbid),
        (
            "M5_Heavy_CycleV2",
            "M5HeavyCycleV2",
            true,
            &m5_set,
            &empty_forbid,
        ),
    ];
    for (dir_name, arm_json, is_m5, allowed_set, forbidden_set) in vaults_spec {
        let adir = v_dir.join(dir_name);
        let mut tr_syms = BTreeSet::new();
        let tr_raw = fs::read_to_string(adir.join("trades.jsonl"))?;
        for line in tr_raw.lines().filter(|l| !l.trim().is_empty()) {
            let v: serde_json::Value = serde_json::from_str(line)?;
            check(
                v["arm"] == arm_json,
                &format!("cross-arm contamination in {dir_name}/trades.jsonl"),
            )?;
            let tr: VaultTradeRecord = serde_json::from_str(line)?;
            check(
                allowed_set.contains(tr.symbol.as_str())
                    && !forbidden_set.contains(tr.symbol.as_str())
                    && tr.symbol != ORACLE_SYMBOL
                    && tr.symbol != "ETHUSDT",
                &format!(
                    "cross-universe trade {} leaked into {}",
                    tr.symbol, dir_name
                ),
            )?;
            tr_syms.insert(tr.symbol);
        }
        if is_m5 {
            check(
                tr_syms.contains("LTCUSDT")
                    && tr_syms.contains("INJUSDT")
                    && tr_syms.contains("SOLUSDT"),
                "M5Heavy must trade LTCUSDT, INJUSDT & SOLUSDT",
            )?;
        } else {
            check(
                tr_syms.contains("SOLUSDT")
                    && !tr_syms.contains("LTCUSDT")
                    && !tr_syms.contains("INJUSDT"),
                &format!("{dir_name} must trade SOLUSDT and exclude M5_HEAVY_EXTRA_6"),
            )?;
        }

        let ev_raw = fs::read_to_string(adir.join("events.jsonl"))?;
        let mut has_fund_ltc = false;
        for line in ev_raw.lines().filter(|l| !l.trim().is_empty()) {
            let v: serde_json::Value = serde_json::from_str(line)?;
            check(
                v["arm"] == arm_json,
                &format!("cross-arm contamination in {dir_name}/events.jsonl"),
            )?;
            if let VaultEventRecord::FundingSettlement { symbol, .. } =
                serde_json::from_str::<VaultEventRecord>(line)?
            {
                check(
                    allowed_set.contains(symbol.as_str()),
                    "funding leaked across universe",
                )?;
                if symbol == "LTCUSDT" {
                    has_fund_ltc = true;
                }
            }
        }
        if is_m5 {
            check(
                has_fund_ltc,
                "M5_Heavy must log FundingSettlement for LTCUSDT",
            )?;
        }

        let reg_raw = fs::read_to_string(adir.join("regime_1m.jsonl"))?;
        let reg_lines: Vec<&str> = reg_raw.lines().filter(|l| !l.trim().is_empty()).collect();
        check(!reg_lines.is_empty(), "regime_1m.jsonl non-empty")?;
        for line in reg_lines {
            let v: serde_json::Value = serde_json::from_str(line)?;
            check(
                v["arm"] == arm_json && v.get("symbols").is_none(),
                &format!("cross-arm contamination or symbols[] in {dir_name}/regime_1m.jsonl"),
            )?;
            let _reg: VaultRegimeRecord = serde_json::from_str(line)?;
        }
    }
    Ok(())
}

#[test]
fn m5_heavy_shares_m2_steroids_core_and_treasury_identity() -> TestResult {
    let m5 = policy_for(ArmId::M5HeavyRef);
    check(
        m5.funding_indexed_tp()
            && m5.cancel_resting_entry_on_close()
            && (m5.min_entry_clip_ratio() - 0.50).abs() < 1e-12
            && m5.uses_treasury_option_a_plus()
            && m5.uses_surgical_pruning_v13()
            && m5.vault_dir_name() == "M5_Heavy_Ref"
            && m5.allowed_symbols() == M5_HEAVY_17,
        "M5HeavyRef must enable all V1.3 hooks, treasury, pruning, M5_Heavy_Ref vault, and M5_HEAVY_17",
    )?;
    for (u_bps, sc) in [(0.0, 0.50), (1.5, 0.45), (1.5, 0.55), (2.0, 0.65)] {
        let sig = EntrySignal {
            symbol: "LTCUSDT".into(),
            side: Side::Long,
            score_3f: sc,
            ofi_l1: 0.6,
            tfi_5s: 0.5,
            l2_geom: 0.4,
            u_bps,
            binance_tfi_5s: 0.2,
            eta_t: 0.2,
            deta_dt: 0.0,
            r_signed: 0.0,
            spread_bps: 1.0,
            sigma_60s_bps: 15.0,
            u_btc_10s_bps: 0.0,
            tfi_btc_5s: 0.0,
            bid_e8: 100 * E8,
            ask_e8: 100 * E8 + 100_000,
            bid_qty_e8: 10 * E8,
            ask_qty_e8: 10 * E8,
        };
        check(
            m5.check_entry(&sig, 3, 0, false) == M3_POLICY.check_entry(&sig, 3, 0, false),
            "M5Heavy check_entry must match M3 M2SteroidsConfig identically",
        )?;
        check(
            m5.should_abort_queue(Side::Long, 80, 100, 0.0, -u_bps - 0.6, 0.0)
                == M3_POLICY.should_abort_queue(Side::Long, 80, 100, 0.0, -u_bps - 0.6, 0.0),
            "M5Heavy should_abort_queue must match M3 identically",
        )?;
    }
    check(
        m5.should_abort_queue(Side::Long, 80, 100, 0.0, -0.6, 0.0)
            == Some(QueueAbortReason::OracleToxic),
        "M5Heavy must use strict -0.6 bps Oracle queue abort",
    )?;

    // Part A: Option A+ vault sweep + funding-indexed TP shift on M5_HEAVY_17 LTCUSDT
    let dir_a = TempDirGuard::new("va3_p2_m5_a")?;
    let mut r_a = AblationRunner::with_policies_and_tiers(
        4.0,
        0,
        vec![&M5_HEAVY_REF_POLICY],
        &[CapitalTier::from_usd(64)],
    );
    r_a.enable_vaults(dir_a.0.as_path())?;
    r_a.process_event(&ev_spec(1, "LTCUSDT", 100_000, 10_000_000))?;
    let mut t = SEC;
    for _ in 0..120 {
        t = open_long_pos(&mut r_a, t, "LTCUSDT", 100 * E8, 20_000_000, true)?;
        t += SEC;
        r_a.process_event(&ev_fund(t, "LTCUSDT", 0.0002, 100 * E8))?;
        t += SEC;
        let sh = funding_tp_shift_e8((20_000_000_i128 * 100 * 2) / 10_000, 20_000_000);
        let tp_target = 100 * E8 + 16_000_000 + sh + 200_000;
        r_a.process_event(&ev_obbo(t, "LTCUSDT", tp_target, tp_target + 100_000))?;
        r_a.process_event(&ev_book(
            t,
            "LTCUSDT",
            tp_target,
            tp_target + 100_000,
            20 * E8,
            20 * E8,
        ))?;
        r_a.process_event(&ev_trade(
            t + 10 * MS,
            "LTCUSDT",
            Side::Long,
            tp_target + 100_000,
            50 * E8,
        ))?;
        t += 70 * SEC;
    }
    let sum_a = r_a.finish(0)?;
    check(
        sum_a.global_max_abs_drift_e8 == 0 && sum_a.portfolios[0].trades_closed == 120,
        "M5Heavy Part A 120 trades 0 drift",
    )?;
    let m5_sum_a: VaultArmSummary = serde_json::from_str(&fs::read_to_string(
        dir_a.0.join("M5_Heavy_Ref/summary.json"),
    )?)?;
    let tt_a = &m5_sum_a.treasury_tiers[0];
    let p_a = &m5_sum_a.tiers[0];
    check(
        tt_a.sweeps_count >= 1
            && tt_a.vault_locked_e8 > 0
            && p_a.wallet_e8 + tt_a.vault_locked_e8 - CapitalTier::from_usd(64).initial_wallet_e8()
                == p_a.realized_net_e8,
        "M5Heavy Option A+ must sweep vault_locked > 0 with exact accounting identity",
    )?;

    // Part B: Level 0 Anti-Stub + Level 1 >= 8h + Level 2 Emergency on LTCUSDT / INJUSDT
    let dir_b = TempDirGuard::new("va3_p2_m5_b")?;
    let mut r_b = AblationRunner::with_policies_and_tiers(
        4.0,
        0,
        vec![&M5_HEAVY_REF_POLICY],
        &[CapitalTier::tier2000()],
    );
    r_b.enable_vaults(dir_b.0.as_path())?;
    r_b.process_event(&ev_spec(1, "LTCUSDT", 100_000, 10_000_000))?;
    r_b.process_event(&ev_spec(2, "INJUSDT", 100_000, 10_000_000))?;
    let mut tb = SEC;
    for _ in 0..45 {
        tb = open_long_pos(&mut r_b, tb, "LTCUSDT", 100 * E8, 650_000_000, true)?;
        tb += 2 * SEC;
        r_b.process_event(&ev_obbo(
            tb,
            "LTCUSDT",
            100 * E8 + 17_000_000,
            100 * E8 + 18_000_000,
        ))?;
        r_b.process_event(&ev_book(
            tb,
            "LTCUSDT",
            100 * E8 + 17_000_000,
            100 * E8 + 18_000_000,
            20 * E8,
            20 * E8,
        ))?;
        r_b.process_event(&ev_trade(
            tb + 10 * MS,
            "LTCUSDT",
            Side::Long,
            100 * E8 + 18_000_000,
            1_000 * E8,
        ))?;
        tb += 70 * SEC;
    }
    // Stub on INJUSDT (3.05% fill ratio -> Level 0 Anti-Stub after 31 min + 60s + 5ms wire RTT)
    tb = open_long_pos(&mut r_b, tb, "INJUSDT", 100 * E8, 20_000_000, false)?;
    tb += 31 * 60 * SEC;
    r_b.process_event(&ev_book(
        tb,
        "INJUSDT",
        99 * E8 + 98_000_000,
        99 * E8 + 99_000_000,
        20 * E8,
        20 * E8,
    ))?;
    tb += 61 * SEC;
    r_b.process_event(&ev_book(
        tb,
        "INJUSDT",
        99 * E8 + 98_000_000,
        99 * E8 + 99_000_000,
        20 * E8,
        20 * E8,
    ))?;
    tb += 5 * MS;
    r_b.process_event(&ev_book(
        tb,
        "INJUSDT",
        99 * E8 + 98_000_000,
        99 * E8 + 99_000_000,
        20 * E8,
        20 * E8,
    ))?;
    // Level 1 + Level 2 position on LTCUSDT
    tb += 10 * SEC;
    tb = open_long_pos(&mut r_b, tb, "LTCUSDT", 100 * E8, 120_000_000, false)?;
    tb += 9 * HOUR;
    r_b.process_event(&ev_book(
        tb,
        "LTCUSDT",
        98 * E8 + 50_000_000,
        98 * E8 + 51_000_000,
        20 * E8,
        20 * E8,
    ))?;
    tb += 60 * SEC;
    r_b.process_event(&ev_book(
        tb,
        "LTCUSDT",
        90 * E8 + 5_000_000,
        90 * E8 + 6_000_000,
        20 * E8,
        20 * E8,
    ))?;
    tb += 5 * MS;
    r_b.process_event(&ev_book(
        tb,
        "LTCUSDT",
        90 * E8 + 5_000_000,
        90 * E8 + 6_000_000,
        20 * E8,
        20 * E8,
    ))?;

    let sum_b = r_b.finish(0)?;
    check(
        sum_b.global_max_abs_drift_e8 == 0,
        "M5Heavy Part B zero drift",
    )?;
    let tr_b: Vec<VaultTradeRecord> =
        fs::read_to_string(dir_b.0.join("M5_Heavy_Ref/trades.jsonl"))?
            .lines()
            .map(serde_json::from_str)
            .collect::<Result<_, _>>()?;
    check(
        tr_b.iter().any(|r| {
            r.exit_reason == ExitReason::PruneAntiStub
                && r.prune_rule == PruneRule::AntiStub.as_str()
        }) && tr_b.iter().any(|r| {
            r.exit_reason == ExitReason::PruneEmergency
                && r.prune_rule == PruneRule::Emergency.as_str()
        }),
        "M5Heavy must exercise Level 0 AntiStub & Level 2 Emergency pruning",
    )?;
    let ev_b = fs::read_to_string(dir_b.0.join("M5_Heavy_Ref/events.jsonl"))?;
    check(
        ev_b.contains("\"BreakevenDecay\""),
        "M5Heavy must log Level 1 BreakevenDecay event",
    )?;
    Ok(())
}

fn build_golden_tape() -> String {
    let syms = [
        ("SOLUSDT", 1_000_000, 10_000_000),
        ("SUIUSDT", 10_000, 100_000_000),
        ("AVAXUSDT", 100_000, 10_000_000),
        ("LINKUSDT", 100_000, 10_000_000),
        ("NEARUSDT", 100_000, 100_000_000),
        ("DOGEUSDT", 10_000, 100_000_000),
        ("XRPUSDT", 10_000, 100_000_000),
        ("ADAUSDT", 10_000, 100_000_000),
        ("UNIUSDT", 100_000, 10_000_000),
        ("DOTUSDT", 100_000, 10_000_000),
        ("PENDLEUSDT", 100_000, 100_000_000),
        ("XLMUSDT", 10_000, 100_000_000),
    ];
    let mut evs: Vec<String> = Vec::with_capacity(115);
    for (i, (s, tk, st)) in syms.iter().enumerate() {
        evs.push(j(ev_spec(i as i64 + 1, s, *tk, *st)));
    }
    evs.extend([
        j(ev_spec(13, "BTCUSDT", 10_000_000, 100_000)),
        "{malformed_golden_line_1".into(),
        j(ev_obbo(SEC, "BTCUSDT", 50_000 * E8, 50_001 * E8)),
        j(ev_otrade(
            SEC + 10 * MS,
            "BTCUSDT",
            Side::Long,
            50_000 * E8,
            5 * E8,
        )),
        j(ev_book(
            2 * SEC,
            "SOLUSDT",
            150 * E8,
            150 * E8 + 1_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_book(
            3 * SEC,
            "SOLUSDT",
            150 * E8 + 30_000_000,
            150 * E8 + 31_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_book(
            4 * SEC,
            "SOLUSDT",
            150 * E8,
            150 * E8 + 1_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_obbo(
            4 * SEC + 5 * MS,
            "SOLUSDT",
            150 * E8 + 4_500_000,
            150 * E8 + 5_500_000,
        )),
        j(ev_otrade(
            4 * SEC + 10 * MS,
            "SOLUSDT",
            Side::Long,
            150 * E8 + 5_000_000,
            50 * E8,
        )),
        j(ev_book(
            4 * SEC + 20 * MS,
            "SOLUSDT",
            150 * E8,
            150 * E8 + 1_000_000,
            100 * E8,
            E8,
        )),
        j(ev_trade(
            4 * SEC + 25 * MS,
            "SOLUSDT",
            Side::Long,
            150 * E8 + 1_000_000,
            60 * E8,
        )),
        j(ev_book(
            4 * SEC + 40 * MS,
            "SOLUSDT",
            150 * E8,
            150 * E8 + 1_000_000,
            100 * E8,
            E8,
        )),
        j(ev_trade(
            4 * SEC + 50 * MS,
            "SOLUSDT",
            Side::Short,
            150 * E8,
            100 * E8 + 10_000_000,
        )),
        j(ev_book(
            4 * SEC + 70 * MS,
            "SOLUSDT",
            150 * E8,
            150 * E8 + 1_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_trade(
            4 * SEC + 80 * MS,
            "SOLUSDT",
            Side::Short,
            150 * E8,
            50 * E8,
        )),
        j(ev_book(
            4 * SEC + 100 * MS,
            "SOLUSDT",
            150 * E8 + 2_000_000,
            150 * E8 + 3_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_book(
            6 * SEC,
            "SOLUSDT",
            150 * E8 + 11_000_000,
            150 * E8 + 12_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_trade(
            6 * SEC + 10 * MS,
            "SOLUSDT",
            Side::Long,
            150 * E8 + 12_000_000,
            50 * E8,
        )),
        j(ev_book(
            8 * SEC,
            "SOLUSDT",
            150 * E8 + 26_000_000,
            150 * E8 + 27_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_trade(
            8 * SEC + 10 * MS,
            "SOLUSDT",
            Side::Long,
            150 * E8 + 27_000_000,
            50 * E8,
        )),
        j(ev_book(
            10 * SEC,
            "SOLUSDT",
            150 * E8 + 14_000_000,
            150 * E8 + 15_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_book(
            10 * SEC + 20 * MS,
            "SOLUSDT",
            150 * E8 + 14_000_000,
            150 * E8 + 15_000_000,
            10 * E8,
            10 * E8,
        )),
        j(ev_trade(
            10 * SEC + 30 * MS,
            "SOLUSDT",
            Side::Long,
            150 * E8 + 16_000_000,
            50 * E8,
        )),
        j(ev_book(
            20 * SEC,
            "SUIUSDT",
            2 * E8,
            2 * E8 + 10_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            21 * SEC,
            "SUIUSDT",
            2 * E8 + 70_000,
            2 * E8 + 80_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            22 * SEC,
            "SUIUSDT",
            2 * E8,
            2 * E8 + 10_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_obbo(
            22 * SEC + 5 * MS,
            "SUIUSDT",
            2 * E8,
            2 * E8 + 10_000,
        )),
        j(ev_book(
            22 * SEC + 20 * MS,
            "SUIUSDT",
            2 * E8,
            2 * E8 + 10_000,
            200 * E8,
            5 * E8,
        )),
        j(ev_trade(
            22 * SEC + 25 * MS,
            "SUIUSDT",
            Side::Long,
            2 * E8 + 10_000,
            200 * E8,
        )),
        j(ev_book(
            22 * SEC + 40 * MS,
            "SUIUSDT",
            2 * E8,
            2 * E8 + 10_000,
            200 * E8,
            5 * E8,
        )),
        j(ev_trade(
            22 * SEC + 50 * MS,
            "SUIUSDT",
            Side::Short,
            2 * E8,
            500 * E8,
        )),
        j(ev_fund(23 * SEC, "SUIUSDT", 0.0001, 2 * E8)),
        j(ev_book(
            24 * SEC,
            "SUIUSDT",
            2 * E8 - 940_000,
            2 * E8 - 930_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            26 * SEC,
            "SUIUSDT",
            2 * E8 - 940_000,
            2 * E8 - 930_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            26 * SEC + 50 * MS,
            "SUIUSDT",
            2 * E8 - 940_000,
            2 * E8 - 930_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            30 * SEC,
            "SUIUSDT",
            2 * E8 + 180_000,
            2 * E8 + 190_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_trade(
            30 * SEC + 10 * MS,
            "SUIUSDT",
            Side::Long,
            2 * E8 + 200_000,
            500 * E8,
        )),
        j(ev_book(
            40 * SEC,
            "AVAXUSDT",
            30 * E8,
            30 * E8 + 100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            41 * SEC,
            "AVAXUSDT",
            30 * E8 + 6_000_000,
            30 * E8 + 6_100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            42 * SEC,
            "AVAXUSDT",
            30 * E8,
            30 * E8 + 100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_obbo(
            42 * SEC + 5 * MS,
            "AVAXUSDT",
            29 * E8 + 90_000_000,
            29 * E8 + 90_100_000,
        )),
        j(ev_otrade(
            42 * SEC + 10 * MS,
            "AVAXUSDT",
            Side::Short,
            29 * E8 + 90_000_000,
            100 * E8,
        )),
        j(ev_book(
            42 * SEC + 20 * MS,
            "AVAXUSDT",
            30 * E8,
            30 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_trade(
            42 * SEC + 25 * MS,
            "AVAXUSDT",
            Side::Long,
            30 * E8 + 100_000,
            100 * E8,
        )),
        j(ev_book(
            42 * SEC + 40 * MS,
            "AVAXUSDT",
            30 * E8,
            30 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_trade(
            42 * SEC + 50 * MS,
            "AVAXUSDT",
            Side::Short,
            30 * E8,
            200 * E8,
        )),
        j(ev_book(
            46 * SEC,
            "AVAXUSDT",
            23 * E8 + 90_000_000,
            24 * E8,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            50 * SEC,
            "XRPUSDT",
            2 * E8,
            2 * E8 + 10_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            51 * SEC,
            "XRPUSDT",
            2 * E8 + 400_000,
            2 * E8 + 410_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            52 * SEC,
            "XRPUSDT",
            2 * E8,
            2 * E8 + 10_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_obbo(
            52 * SEC + 5 * MS,
            "XRPUSDT",
            2 * E8 + 60_000,
            2 * E8 + 70_000,
        )),
        j(ev_otrade(
            52 * SEC + 10 * MS,
            "XRPUSDT",
            Side::Long,
            2 * E8 + 65_000,
            200 * E8,
        )),
        j(ev_book(
            52 * SEC + 20 * MS,
            "XRPUSDT",
            2 * E8,
            2 * E8 + 10_000,
            200 * E8,
            5 * E8,
        )),
        j(ev_trade(
            52 * SEC + 25 * MS,
            "XRPUSDT",
            Side::Long,
            2 * E8 + 10_000,
            200 * E8,
        )),
        j(ev_book(
            52 * SEC + 40 * MS,
            "XRPUSDT",
            2 * E8,
            2 * E8 + 10_000,
            200 * E8,
            5 * E8,
        )),
        j(ev_trade(
            52 * SEC + 50 * MS,
            "XRPUSDT",
            Side::Short,
            2 * E8,
            500 * E8,
        )),
        j(ev_book(
            53 * SEC,
            "XRPUSDT",
            2 * E8 - 1_400_000,
            2 * E8 - 1_390_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            55 * SEC,
            "XRPUSDT",
            2 * E8 - 1_400_000,
            2 * E8 - 1_390_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            55 * SEC + 50 * MS,
            "XRPUSDT",
            2 * E8 - 1_400_000,
            2 * E8 - 1_390_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            60 * SEC,
            "LINKUSDT",
            15 * E8,
            15 * E8 + 100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            61 * SEC,
            "LINKUSDT",
            15 * E8 + 3_000_000,
            15 * E8 + 3_100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            62 * SEC,
            "LINKUSDT",
            15 * E8,
            15 * E8 + 100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_obbo(
            62 * SEC + 5 * MS,
            "LINKUSDT",
            15 * E8 + 400_000,
            15 * E8 + 500_000,
        )),
        j(ev_otrade(
            62 * SEC + 10 * MS,
            "LINKUSDT",
            Side::Long,
            15 * E8 + 450_000,
            80 * E8,
        )),
        j(ev_book(
            62 * SEC + 20 * MS,
            "LINKUSDT",
            15 * E8,
            15 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_trade(
            62 * SEC + 25 * MS,
            "LINKUSDT",
            Side::Long,
            15 * E8 + 100_000,
            100 * E8,
        )),
        j(ev_book(
            62 * SEC + 40 * MS,
            "LINKUSDT",
            15 * E8,
            15 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_obbo(
            63 * SEC,
            "LINKUSDT",
            14 * E8 + 99_800_000,
            14 * E8 + 99_900_000,
        )),
        j(ev_otrade(
            63 * SEC + 5 * MS,
            "LINKUSDT",
            Side::Short,
            14 * E8 + 99_800_000,
            200 * E8,
        )),
        j(ev_book(
            63 * SEC + 10 * MS,
            "LINKUSDT",
            15 * E8,
            15 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_obbo(
            64 * SEC,
            "LINKUSDT",
            14 * E8 + 95_000_000,
            14 * E8 + 95_100_000,
        )),
        j(ev_book(
            64 * SEC + 10 * MS,
            "LINKUSDT",
            15 * E8,
            15 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_book(
            65 * SEC + 500 * MS,
            "LINKUSDT",
            15 * E8 + 500_000,
            15 * E8 + 600_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            80 * SEC,
            "NEARUSDT",
            5 * E8,
            5 * E8 + 1_000_000,
            50 * E8,
            E8,
        )),
        j(ev_trade(
            80 * SEC + 10 * MS,
            "NEARUSDT",
            Side::Long,
            5 * E8 + 1_000_000,
            50 * E8,
        )),
        j(ev_obbo(82 * SEC, "BTCUSDT", 50_000 * E8, 50_001 * E8)),
        j(ev_obbo(83 * SEC, "BTCUSDT", 49_900 * E8, 49_901 * E8)),
        j(ev_otrade(
            83 * SEC + 5 * MS,
            "BTCUSDT",
            Side::Short,
            49_900 * E8,
            50 * E8,
        )),
        j(ev_book(
            83 * SEC + 20 * MS,
            "NEARUSDT",
            5 * E8,
            5 * E8 + 100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            84 * SEC + 20 * MS,
            "NEARUSDT",
            5 * E8 + 1_000_000,
            5 * E8 + 1_100_000,
            20 * E8,
            20 * E8,
        )),
        j(ev_book(
            85 * SEC + 20 * MS,
            "NEARUSDT",
            5 * E8,
            5 * E8 + 100_000,
            100 * E8,
            E8,
        )),
        j(ev_obbo(
            85 * SEC + 25 * MS,
            "NEARUSDT",
            5 * E8 + 200_000,
            5 * E8 + 300_000,
        )),
        j(ev_otrade(
            85 * SEC + 30 * MS,
            "NEARUSDT",
            Side::Long,
            5 * E8 + 250_000,
            50 * E8,
        )),
        j(ev_trade(
            85 * SEC + 35 * MS,
            "NEARUSDT",
            Side::Long,
            5 * E8 + 100_000,
            100 * E8,
        )),
        j(ev_obbo(98 * SEC, "BTCUSDT", 50_000 * E8, 50_001 * E8)),
        j(ev_otrade(
            98 * SEC + 5 * MS,
            "BTCUSDT",
            Side::Long,
            50_000 * E8,
            100 * E8,
        )),
        j(ev_book(
            100 * SEC,
            "DOGEUSDT",
            E8,
            E8 + 10_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            101 * SEC,
            "DOGEUSDT",
            E8 + 200_000,
            E8 + 210_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_book(
            102 * SEC,
            "DOGEUSDT",
            E8,
            E8 + 10_000,
            50 * E8,
            50 * E8,
        )),
        j(ev_obbo(
            102 * SEC + 5 * MS,
            "DOGEUSDT",
            E8 + 30_000,
            E8 + 40_000,
        )),
        j(ev_otrade(
            102 * SEC + 10 * MS,
            "DOGEUSDT",
            Side::Long,
            E8 + 35_000,
            200 * E8,
        )),
        j(ev_book(
            102 * SEC + 20 * MS,
            "DOGEUSDT",
            E8,
            E8 + 10_000,
            300 * E8,
            5 * E8,
        )),
        j(ev_trade(
            102 * SEC + 25 * MS,
            "DOGEUSDT",
            Side::Long,
            E8 + 10_000,
            300 * E8,
        )),
        j(ev_book(
            102 * SEC + 40 * MS,
            "DOGEUSDT",
            E8,
            E8 + 10_000,
            300 * E8,
            5 * E8,
        )),
        j(ev_trade(
            102 * SEC + 50 * MS,
            "DOGEUSDT",
            Side::Short,
            E8,
            600 * E8,
        )),
    ]);
    for sec in [135, 170, 210, 250, 283, 285] {
        evs.push(j(ev_book(
            sec * SEC,
            "DOGEUSDT",
            E8 + 10_000,
            E8 + 20_000,
            50 * E8,
            50 * E8,
        )));
    }
    evs.push("not_json_golden_line_2".into());
    evs.push(j(ev_book(
        286 * SEC,
        "DOGEUSDT",
        E8 + 20_000,
        E8 + 30_000,
        50 * E8,
        50 * E8,
    )));
    evs.join("\n") + "\n"
}

#[test]
fn frozen_parity_m0_m2_m3_on_golden_tape() -> TestResult {
    let dir = TempDirGuard::new("va3_p2_parity")?;
    let tape_p = dir.0.join("golden.ndjson");
    let p_p = dir.0.join("pulses.jsonl");
    let s_p = dir.0.join("summary.json");
    let t_p = dir.0.join("trades.jsonl");
    fs::write(&tape_p, build_golden_tape())?;

    run_cli([
        "vortex-alfa",
        "paper-live-ablation",
        "--input",
        tape_p.to_str().ok_or("tape")?,
        "--rtt-ms",
        "4.0",
        "--pulse-secs",
        "30",
        "--out-jsonl",
        p_p.to_str().ok_or("p")?,
        "--summary-json",
        s_p.to_str().ok_or("s")?,
        "--trades-jsonl",
        t_p.to_str().ok_or("t")?,
    ])?;
    let summary: AblationSummary = serde_json::from_str(&fs::read_to_string(&s_p)?)?;
    check(
        summary.global_max_abs_drift_e8 == 0
            && summary.portfolios.len() == 64
            && summary.m_cum_ref == 344,
        "default 64 portfolios (16 arms x 4 tiers), m_cum_ref=344, 0 drift",
    )?;
    for arm in ArmId::ALL {
        for tier in CapitalTier::ALL {
            check(
                summary
                    .portfolios
                    .iter()
                    .any(|x| x.arm == arm && x.tier == tier),
                &format!("missing default portfolio for {:?} {:?}", arm, tier),
            )?;
        }
    }

    let v_m3 = VetoCounts {
        oracle: 22,
        hawkes: 0,
        friction: 2,
        vol_cap: 0,
        storm_shield: 0,
        dir_drift: 0,
        btc_guard: 1,
        slot_cap: 0,
        imbalance_penalty: 0,
    };
    for arm in [ArmId::M3Ref, ArmId::M5HeavyRef, ArmId::M4Ref] {
        for tier in CapitalTier::ALL {
            let p = summary
                .portfolios
                .iter()
                .find(|x| x.arm == arm && x.tier == tier)
                .ok_or("missing default Ref portfolio")?;
            check(
                p.trades_closed == 3
                    && p.liquidations_count == 0
                    && p.funding_e8 == 0
                    && p.veto_breakdown.vol_cap == 0
                    && p.max_abs_drift_e8 == 0,
                &format!("default Ref parity mismatch for {:?} {:?}", arm, tier),
            )?;
        }
        let p2k = summary
            .portfolios
            .iter()
            .find(|x| x.arm == arm && x.tier == CapitalTier::tier2000())
            .ok_or("missing tier2000 Ref portfolio")?;
        check(
            p2k.wallet_e8 == 199_596_107_060
                && p2k.equity_mtm_e8 == 199_596_107_060
                && p2k.realized_net_e8 == -403_892_940
                && p2k.fees_e8 == 93_092_940
                && p2k.funding_e8 == 0
                && p2k.trades_closed == 3
                && p2k.liquidations_count == 0
                && p2k.queue_aborts_count == 2
                && p2k.veto_breakdown == v_m3
                && p2k.max_abs_drift_e8 == 0,
            &format!("default Tier2000 Ref parity mismatch for {:?}", arm),
        )?;
    }
    for p in &summary.portfolios {
        check(p.max_abs_drift_e8 == 0, "all portfolios 0 drift")?;
        if matches!(
            p.arm,
            ArmId::M3CycleV2
                | ArmId::M3TargetV3
                | ArmId::M5HeavyCycleV2
                | ArmId::M5HeavyTargetV3
                | ArmId::M4FortressV3
                | ArmId::M4TargetV3
                | ArmId::M4TargetV4
        ) {
            check(
                p.trades_closed == 0 && p.veto_breakdown.vol_cap >= 1,
                &format!(
                    "expected VolCap veto on 154bps golden spike for {:?}, got closed={} vol_cap={}",
                    p.arm, p.trades_closed, p.veto_breakdown.vol_cap
                ),
            )?;
        }
    }
    let _ = fs::read_to_string(&p_p)?;
    let _ = fs::read_to_string(&t_p)?;

    // Explicit 2-tier (64,2000) pass -> 20 portfolios & exact frozen Tier64/Tier2000 parity
    let p_64 = dir.0.join("pulses_64.jsonl");
    let s_64 = dir.0.join("summary_64.json");
    let t_64 = dir.0.join("trades_64.jsonl");
    run_cli([
        "vortex-alfa",
        "paper-live-ablation",
        "--input",
        tape_p.to_str().ok_or("tape")?,
        "--rtt-ms",
        "4.0",
        "--pulse-secs",
        "30",
        "--tiers",
        "64,2000",
        "--out-jsonl",
        p_64.to_str().ok_or("p64")?,
        "--summary-json",
        s_64.to_str().ok_or("s64")?,
        "--trades-jsonl",
        t_64.to_str().ok_or("t64")?,
    ])?;
    let summary_64: AblationSummary = serde_json::from_str(&fs::read_to_string(&s_64)?)?;
    check(
        summary_64.global_max_abs_drift_e8 == 0
            && summary_64.portfolios.len() == 32
            && summary_64.m_cum_ref == 344,
        "2-tier 32 portfolios, m_cum_ref=344, 0 drift",
    )?;
    let expected = [
        (
            ArmId::M3Ref,
            CapitalTier::from_usd(64),
            6_385_151_989_i128,
            -14_848_011_i128,
            3_668_011_i128,
            0_i128,
            3_u64,
            0_u64,
            1_u64,
            v_m3,
        ),
        (
            ArmId::M3Ref,
            CapitalTier::tier2000(),
            199_596_107_060,
            -403_892_940,
            93_092_940,
            0,
            3,
            0,
            2,
            v_m3,
        ),
        (
            ArmId::M5HeavyRef,
            CapitalTier::from_usd(64),
            6_385_151_989,
            -14_848_011,
            3_668_011,
            0,
            3,
            0,
            1,
            v_m3,
        ),
        (
            ArmId::M5HeavyRef,
            CapitalTier::tier2000(),
            199_596_107_060,
            -403_892_940,
            93_092_940,
            0,
            3,
            0,
            2,
            v_m3,
        ),
        (
            ArmId::M4Ref,
            CapitalTier::from_usd(64),
            6_385_151_989,
            -14_848_011,
            3_668_011,
            0,
            3,
            0,
            1,
            v_m3,
        ),
        (
            ArmId::M4Ref,
            CapitalTier::tier2000(),
            199_596_107_060,
            -403_892_940,
            93_092_940,
            0,
            3,
            0,
            2,
            v_m3,
        ),
    ];
    for (arm, tier, w, net, fee, fund, tr_c, liq, qa, veto) in expected {
        let p = summary_64
            .portfolios
            .iter()
            .find(|x| x.arm == arm && x.tier == tier)
            .ok_or("missing V4.1 ref")?;
        check(
            p.wallet_e8 == w
                && p.equity_mtm_e8 == w
                && p.realized_net_e8 == net
                && p.fees_e8 == fee
                && p.funding_e8 == fund
                && p.trades_closed == tr_c
                && p.liquidations_count == liq
                && p.queue_aborts_count == qa
                && p.veto_breakdown == veto
                && p.max_abs_drift_e8 == 0,
            &format!("V4.1 Ref parity mismatch for {:?} {:?}", arm, tier),
        )?;
    }
    let _ = fs::read_to_string(&p_64)?;
    let _ = fs::read_to_string(&t_64)?;
    let _ = json!({"parity": true});
    Ok(())
}
