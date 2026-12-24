#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};

use vortex_alfa::application::ablation_bg01_eval::{
    build_bg01_record, Bg01Slot, Bg04CorridorOutcome, Bg04TpPassOutcome, FirstHit1020,
    PostTpFirstHit60sRecord, BG01_TIMEOUT_MS,
};
use vortex_alfa::application::ablation_bg01_tracker::{Bg01ArmTray, Bg01Tracker};
use vortex_alfa::application::ablation_post_close::MAX_TRACKED_SYMS;
use vortex_alfa::application::ablation_runner::{
    AblationRunner, AblationSummary, ClosedTradeRecord, M_CUM_REF,
};
use vortex_alfa::application::ablation_v43_sensors::{
    capture_exit_micro_snap, resolve_exit_queue_wait_ms, ExitMicroSnap,
};
use vortex_alfa::application::ablation_vault_types::{
    VaultEventRecord, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::m3_cycle_variants::M3_V2_POLICY;
use vortex_alfa::domain::arms::m3_sprt_bounded::M3_POLICY;
use vortex_alfa::domain::arms::m5_heavy_variants::{M5_HEAVY_REF_POLICY, M5_HEAVY_V2_POLICY};
use vortex_alfa::domain::arms::universes::{
    all_v43_tradeable_union, M3_11, M5_HEAVY_17, M5_HEAVY_EXTRA_6, ORACLE_SYMBOL, UNIVERSE_18,
};
use vortex_alfa::domain::arms::{active_arm_registry, policy_for, ACTIVE_ARMS};
use vortex_alfa::domain::cycle_flush::CycleFlushVariant;
use vortex_alfa::domain::signals::ablation_signals::{SignalEngine, SymbolBg05State};
use vortex_alfa::domain::signals::ablation_types::{
    ArmId, CapitalTier, ExitReason, LiveEvent, OPERABLE_SYMBOLS,
};
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;
const HOUR_24: i64 = 24 * 3_600 * SEC;

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43c_{tag}_{}_{seq}", std::process::id()));
        if p.exists() {
            fs::remove_dir_all(&p)?;
        }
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
    if cond {
        Ok(())
    } else {
        Err(msg.into())
    }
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
    LiveEvent::BookL2 {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        bids: vec![[bid, bq]],
        asks: vec![[ask, aq]],
        bid_l5_e8: 0,
        ask_l5_e8: 0,
    }
}

fn ev_book_l5(
    t: i64,
    sym: &str,
    bid: i64,
    ask: i64,
    bq: i64,
    aq: i64,
    (bid_l5, ask_l5): (i128, i128),
) -> LiveEvent {
    LiveEvent::BookL2 {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        bids: vec![[bid, bq]],
        asks: vec![[ask, aq]],
        bid_l5_e8: bid_l5,
        ask_l5_e8: ask_l5,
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
        bid_qty_e8: 100 * E8,
        ask_qty_e8: 100 * E8,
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

fn ev_funding(t: i64, sym: &str, fr: f64, px: i64, set: bool) -> LiveEvent {
    LiveEvent::FundingTick {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        funding_rate: fr,
        next_funding_ns: t + 8 * 3_600 * SEC,
        mark_price_e8: px,
        index_price_e8: px,
        is_settlement: set,
        open_interest_e8: None,
    }
}

fn seed_all_24_specs(run: &mut AblationRunner) -> TestResult {
    run.process_event(&ev_spec(1, ORACLE_SYMBOL, 100_000, 100_000))?;
    for (idx, &sym) in all_v43_tradeable_union().iter().enumerate() {
        let tk = if sym == "1000PEPEUSDT" { 100 } else { 100_000 };
        let step = if sym == "1000PEPEUSDT" {
            100 * E8
        } else {
            1_000_000
        };
        run.process_event(&ev_spec((idx as i64) + 2, sym, tk, step))?;
    }
    run.process_event(&ev_obbo(100, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_otrade(
        101,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;
    Ok(())
}

fn open_long_clean(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<i64, Box<dyn Error>> {
    let bq0 = 1_000 * E8;
    let bq1 = 5_000 * E8;
    let jump = (px / 500).max(tick);
    let obump = (px / 250).max(tick);
    for ev in [
        ev_obbo(t0, sym, px, px + tick),
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t0 + 5 * SEC + 5 * MS, sym, px + obump, px + obump + tick),
        ev_otrade(
            t0 + 5 * SEC + 10 * MS,
            sym,
            Side::Long,
            px + obump,
            500 * E8,
        ),
        ev_book(t0 + 5 * SEC + 20 * MS, sym, px, px + tick, bq1, E8),
        ev_trade(t0 + 5 * SEC + 30 * MS, sym, Side::Short, px, bq1 + fill_qty),
        ev_obbo(t0 + 5 * SEC + 40 * MS, sym, px, px + tick),
        ev_book(t0 + 5 * SEC + 50 * MS, sym, px, px + tick, bq0, bq0),
    ] {
        run.process_event(&ev)?;
    }
    Ok(t0 + 5 * SEC + 50 * MS)
}

fn push_long_tp_win(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<(i64, i64), Box<dyn Error>> {
    let t_open = open_long_clean(run, t0, sym, px, tick, fill_qty)?;
    let tp_px = px + (px * 16) / 10_000;
    let t_ask = t_open + 2 * SEC;
    let t_fill = t_ask + 10 * MS;
    run.process_event(&ev_book(
        t_ask,
        sym,
        tp_px,
        tp_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_obbo(t_ask, sym, tp_px, tp_px + tick))?;
    run.process_event(&ev_trade(
        t_fill,
        sym,
        Side::Long,
        tp_px + tick,
        10_000 * E8,
    ))?;
    Ok((t_fill + 120 * SEC, t_fill))
}

fn read_raw_jsonl(path: &std::path::Path) -> Result<Vec<serde_json::Value>, Box<dyn Error>> {
    let mut out = Vec::new();
    for ln in fs::read_to_string(path)?
        .lines()
        .filter(|l| !l.trim().is_empty())
    {
        out.push(serde_json::from_str(ln)?);
    }
    Ok(out)
}

#[test]
fn point1_matrix_16x4_24_symbols_mcum344_29_diffs_and_zero_drift() -> TestResult {
    check(
        ArmId::COUNT == 16 && ACTIVE_ARMS.len() == 16 && active_arm_registry().len() == 16,
        "ArmId/ACTIVE_ARMS/registry count must be 16",
    )?;
    let expected_arms = [
        ArmId::M3Ref,
        ArmId::M3CycleV2,
        ArmId::M3TargetV3,
        ArmId::M3Target01,
        ArmId::M3Manual,
        ArmId::M5HeavyRef,
        ArmId::M5HeavyCycleV2,
        ArmId::M5HeavyTargetV3,
        ArmId::M5HeavyTarget01,
        ArmId::M5Manual,
        ArmId::M4Ref,
        ArmId::M4FortressV3,
        ArmId::M4TargetV3,
        ArmId::M4TargetV4,
        ArmId::M4Target01,
        ArmId::M4Manual,
    ];
    check(
        ArmId::ALL == expected_arms,
        "ArmId::ALL canonical M3->M5->M4 order mismatch",
    )?;
    check(
        CapitalTier::ALL.len() == 4 && M_CUM_REF == 344 && MAX_TRACKED_SYMS == 24,
        "tiers=4, M_CUM_REF=344, MAX_TRACKED_SYMS=24 invariant failed",
    )?;

    let union = all_v43_tradeable_union();
    check(
        union.len() == 23 && !union.contains(&ORACLE_SYMBOL),
        "union must be 23 operables",
    )?;
    let mut full_24: BTreeSet<&str> = union.iter().copied().collect();
    full_24.insert(ORACLE_SYMBOL);
    check(
        full_24.len() == MAX_TRACKED_SYMS,
        "BTCUSDT + 23 operables must equal 24",
    )?;

    check(
        M3_11 == OPERABLE_SYMBOLS && !M3_11.contains(&"PENDLEUSDT"),
        "M3_11 must equal OPERABLE_SYMBOLS and exclude PENDLEUSDT",
    )?;
    check(
        M5_HEAVY_17.len() == 17
            && M5_HEAVY_17.iter().take(11).eq(M3_11.iter())
            && M5_HEAVY_17.iter().skip(11).eq(M5_HEAVY_EXTRA_6.iter()),
        "M5_HEAVY_17 must equal M3_11 + M5_HEAVY_EXTRA_6",
    )?;
    check(
        UNIVERSE_18.len() == 18 && UNIVERSE_18.contains(&"PENDLEUSDT"),
        "UNIVERSE_18 must keep 18 symbols including PENDLEUSDT",
    )?;
    for &purged_m1 in &["FILUSDT", "IOTXUSDT", "NMRUSDT", "RIVERUSDT", "ZETAUSDT"] {
        check(
            !union.contains(&purged_m1),
            &format!("purged {purged_m1} present in union"),
        )?;
    }
    check(
        policy_for(ArmId::M4FortressV3).cycle_flush_variant() == Some(CycleFlushVariant::V2),
        "M4FortressV3 must use CycleFlushVariant::V2",
    )?;

    let dir = TempDirGuard::new("p1_matrix")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
    seed_all_24_specs(&mut run)?;

    let mut t = 10 * SEC;
    for (sym, px, tk) in [
        ("SOLUSDT", 100 * E8, 100_000),
        ("LTCUSDT", 100 * E8, 100_000),
        ("EDENUSDT", 10 * E8, 100_000),
    ] {
        let (t_next, _) = push_long_tp_win(&mut run, t, sym, px, tk, 500 * E8)?;
        t = t_next;
    }
    let t_open = open_long_clean(&mut run, t, "DOGEUSDT", 10 * E8, 100_000, 500 * E8)?;
    run.process_event(&ev_funding(
        t_open + 2 * SEC,
        "DOGEUSDT",
        0.0001,
        10 * E8,
        true,
    ))?;
    run.process_event(&ev_book(
        t_open + 70 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        E8,
        E8,
    ))?;

    let sum: AblationSummary = run.finish(0)?;
    check(
        sum.specs_loaded == 24
            && sum.m_cum_ref == 344
            && sum.portfolios.len() == 64
            && sum.global_max_abs_drift_e8 == 0,
        &format!(
            "summary mismatch specs={} m_cum={} ports={} drift={}",
            sum.specs_loaded,
            sum.m_cum_ref,
            sum.portfolios.len(),
            sum.global_max_abs_drift_e8
        ),
    )?;
    let diffs = [
        &sum.m3_v2_minus_m3_ref,
        &sum.m3_v3_minus_m3_v2,
        &sum.m3_v3_minus_m3_ref,
        &sum.m3_t01_minus_m3_ref,
        &sum.m3_t01_minus_m3_v3,
        &sum.m3_manual_minus_m3_ref,
        &sum.m3_manual_minus_m3_v2,
        &sum.m5_heavy_v2_minus_m5_heavy_ref,
        &sum.m5_heavy_v3_minus_m5_heavy_v2,
        &sum.m5_heavy_v3_minus_m5_heavy_ref,
        &sum.m5_heavy_t01_minus_m5_heavy_ref,
        &sum.m5_heavy_t01_minus_m5_heavy_v3,
        &sum.m5_manual_minus_m5_heavy_ref,
        &sum.m5_manual_minus_m5_heavy_v2,
        &sum.m5_heavy_v2_minus_m3_v2,
        &sum.m5_heavy_v3_minus_m3_v3,
        &sum.m5_heavy_ref_minus_m3_ref,
        &sum.m4_fortress_v3_minus_m4_ref,
        &sum.m4_v3_minus_m4_fortress_v3,
        &sum.m4_v3_minus_m4_ref,
        &sum.m4_v4_minus_m4_fortress_v3,
        &sum.m4_v4_minus_m4_v3,
        &sum.m4_v4_minus_m4_ref,
        &sum.m4_t01_minus_m4_ref,
        &sum.m4_t01_minus_m4_v3,
        &sum.m4_manual_minus_m4_ref,
        &sum.m4_manual_minus_m4_fortress_v3,
        &sum.m4_ref_minus_m3_ref,
        &sum.m4_fortress_v3_minus_m3_v2,
    ];
    for (idx, d) in diffs.iter().enumerate() {
        check(
            d.len() == 4,
            &format!("diff[{idx}] must contain 4 tiers, got {}", d.len()),
        )?;
    }

    let sum_all: VaultSummaryAll =
        serde_json::from_str(&fs::read_to_string(dir.0.join("summary_all.json"))?)?;
    check(
        sum_all.arm_vaults.len() == 16 && sum_all.global_max_abs_drift_e8 == 0,
        "summary_all must contain 16 arm_vaults with 0 drift",
    )?;
    Ok(())
}

#[test]
fn point2_m5_heavy_1to1_parity_on_m3_11_and_exclusive_extra6_firing() -> TestResult {
    // Subtest A: only M3_11 + BTCUSDT ticks -> M5HeavyRef == M3Ref and M5HeavyCycleV2 == M3CycleV2
    let mut r_a = AblationRunner::with_policies_and_tiers(
        4.0,
        60,
        vec![
            &M3_POLICY,
            &M3_V2_POLICY,
            &M5_HEAVY_REF_POLICY,
            &M5_HEAVY_V2_POLICY,
        ],
        &CapitalTier::ALL,
    );
    r_a.process_event(&ev_spec(1, ORACLE_SYMBOL, 100_000, 100_000))?;
    for (i, &sym) in M3_11.iter().enumerate() {
        r_a.process_event(&ev_spec((i as i64) + 2, sym, 100_000, 1_000_000))?;
    }
    r_a.process_event(&ev_obbo(100, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_a.process_event(&ev_otrade(
        101,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let mut t = 10 * SEC;
    let mut closed: Vec<ClosedTradeRecord> = Vec::new();
    for sym in ["SOLUSDT", "DOGEUSDT", "AVAXUSDT"] {
        let (t_next, _) = push_long_tp_win(&mut r_a, t, sym, 100 * E8, 100_000, 500 * E8)?;
        t = t_next;
    }
    let t_open = open_long_clean(&mut r_a, t, "XRPUSDT", 10 * E8, 100_000, 500 * E8)?;
    let _ = r_a.process_event_with(
        &ev_book(
            t_open + 70 * SEC,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            E8,
            E8,
        ),
        &mut |tr| {
            closed.push(tr.clone());
            Ok(())
        },
    )?;
    let sum_a = r_a.finish_with(0, &mut |tr| {
        closed.push(tr.clone());
        Ok(())
    })?;
    check(
        sum_a.global_max_abs_drift_e8 == 0,
        "M3 vs M5 parity drift != 0",
    )?;

    for (a_ref, a_m5) in [
        (ArmId::M3Ref, ArmId::M5HeavyRef),
        (ArmId::M3CycleV2, ArmId::M5HeavyCycleV2),
    ] {
        for tier in CapitalTier::ALL {
            let p1 = sum_a
                .portfolios
                .iter()
                .find(|p| p.arm == a_ref && p.tier == tier)
                .ok_or("p1")?;
            let p2 = sum_a
                .portfolios
                .iter()
                .find(|p| p.arm == a_m5 && p.tier == tier)
                .ok_or("p2")?;
            check(
                p1.wallet_e8 == p2.wallet_e8
                    && p1.equity_mtm_e8 == p2.equity_mtm_e8
                    && p1.realized_net_e8 == p2.realized_net_e8
                    && p1.fees_e8 == p2.fees_e8
                    && p1.trades_closed == p2.trades_closed
                    && p1.wins == p2.wins
                    && p1.veto_breakdown == p2.veto_breakdown,
                &format!("snapshot parity mismatch {a_ref:?} vs {a_m5:?} {tier}: {p1:?} vs {p2:?}"),
            )?;
        }
    }

    // Subtest B: M5_HEAVY_EXTRA_6 fires across M5HeavyRef & M5HeavyCycleV2 while M3 arms stay untouched
    let mut r_b = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    seed_all_24_specs(&mut r_b)?;
    let mut tb = 10 * SEC;
    let mut closed_b: Vec<ClosedTradeRecord> = Vec::new();
    for sym in M5_HEAVY_EXTRA_6 {
        let t_open = open_long_clean(&mut r_b, tb, sym, 100 * E8, 100_000, 500 * E8)?;
        let tp_px = 100 * E8 + 16_000_000;
        let _ = r_b.process_event_with(
            &ev_book(
                t_open + 2 * SEC,
                sym,
                tp_px,
                tp_px + 100_000,
                1_000 * E8,
                1_000 * E8,
            ),
            &mut |tr| {
                closed_b.push(tr.clone());
                Ok(())
            },
        )?;
        let _ = r_b.process_event_with(
            &ev_trade(
                t_open + 2 * SEC + 10 * MS,
                sym,
                Side::Long,
                tp_px + 100_000,
                10_000 * E8,
            ),
            &mut |tr| {
                closed_b.push(tr.clone());
                Ok(())
            },
        )?;
        tb = t_open + 130 * SEC;
    }
    let sum_b = r_b.finish_with(0, &mut |tr| {
        closed_b.push(tr.clone());
        Ok(())
    })?;
    check(
        sum_b.global_max_abs_drift_e8 == 0,
        "M5_HEAVY_EXTRA_6 drift != 0",
    )?;

    for arm in [
        ArmId::M3Ref,
        ArmId::M3CycleV2,
        ArmId::M3TargetV3,
        ArmId::M3Target01,
    ] {
        let c = sum_b
            .portfolios
            .iter()
            .filter(|p| p.arm == arm)
            .map(|p| p.trades_closed)
            .sum::<u64>();
        check(
            c == 0,
            &format!("{arm:?} must NOT trade M5_HEAVY_EXTRA_6, got {c}"),
        )?;
    }
    for arm in [
        ArmId::M5HeavyRef,
        ArmId::M5HeavyCycleV2,
        ArmId::M5HeavyTargetV3,
        ArmId::M5HeavyTarget01,
    ] {
        let tr_syms: BTreeSet<&str> = closed_b
            .iter()
            .filter(|tr| tr.arm == arm)
            .map(|tr| tr.symbol.as_str())
            .collect();
        let exp: BTreeSet<&str> = M5_HEAVY_EXTRA_6.iter().copied().collect();
        check(
            tr_syms == exp,
            &format!("{arm:?} missing M5_HEAVY_EXTRA_6 trades: {tr_syms:?}"),
        )?;
    }
    for arm in [
        ArmId::M4Ref,
        ArmId::M4FortressV3,
        ArmId::M4TargetV3,
        ArmId::M4TargetV4,
        ArmId::M4Target01,
    ] {
        let tr_syms: BTreeSet<&str> = closed_b
            .iter()
            .filter(|tr| tr.arm == arm)
            .map(|tr| tr.symbol.as_str())
            .collect();
        let aave_only: BTreeSet<&str> = ["AAVEUSDT"].into_iter().collect();
        check(
            tr_syms == aave_only,
            &format!("{arm:?} must only trade AAVEUSDT from EXTRA_6: {tr_syms:?}"),
        )?;
    }
    Ok(())
}

#[test]
fn point3_bg01_tier100_all_14_arms_under_no_post_close_and_zero_other_tiers() -> TestResult {
    let dir = TempDirGuard::new("p3_bg01_all10")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&dir.0, false)?;
    check(
        !run.has_post_close_telemetry(),
        "post_close_telemetry must be false",
    )?;
    seed_all_24_specs(&mut run)?;

    let (_, t_close) = push_long_tp_win(
        &mut run,
        10 * SEC,
        "DOGEUSDT",
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let tp_px = 100 * E8 + 16_000_000;
    for s in [5_i64, 15, 60] {
        run.process_event(&ev_book_l5(
            t_close + s * SEC,
            "DOGEUSDT",
            tp_px,
            tp_px + 100_000,
            100 * E8,
            100 * E8,
            (500 * E8_128, 500 * E8_128),
        ))?;
    }
    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "point3 zero drift")?;

    for arm in ArmId::ALL {
        let vdir = policy_for(arm).vault_dir_name();
        let evs = read_raw_jsonl(&dir.0.join(vdir).join("events.jsonl"))?;
        let pc = evs
            .iter()
            .filter(|e| e["event_type"] == "post_close_update")
            .count();
        check(
            pc == 0,
            &format!("{vdir}: expected 0 post_close_update, got {pc}"),
        )?;

        let bg01: Vec<_> = evs
            .iter()
            .filter(|e| e["event_type"] == "post_tp_first_hit_60s")
            .collect();
        check(
            bg01.len() == 1
                && bg01[0]["arm"] == format!("{arm:?}")
                && bg01[0]["tier"] == "Tier100"
                && bg01[0]["eof_truncated"] == false,
            &format!("{vdir}: expected 1 Tier100 non-EOF BG-01 event, got {bg01:?}"),
        )?;
        check(
            bg01.iter().all(|e| e["tier"] == "Tier100"),
            &format!("{vdir}: non-Tier100 BG-01 emission detected"),
        )?;
    }
    Ok(())
}

#[test]
fn point4_bg04_matrices_a_b_executable_bbo_vs_mid_long_and_short_and_slot_size() -> TestResult {
    check(
        size_of::<Bg01Slot>() == 144 && size_of::<Bg01Slot>() <= 160,
        &format!(
            "Bg01Slot size must be 144 <= 160, got {}",
            size_of::<Bg01Slot>()
        ),
    )?;
    check(
        size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680,
        "16-arm Bg01ArmTray array must fit <= 327_680 B",
    )?;

    // Long scenario: entry=99.83, exit=100.00. Wide spread where mid crosses +22.5 bps while bid does not!
    let ent = 9_983_000_000_i64;
    let ex = 10_000_000_000_i64;
    let t0 = 1_000 * SEC;
    let mut trk = Bg01Tracker::new();
    let mut recs: Vec<PostTpFirstHit60sRecord> = Vec::new();
    let push_rec = |r: &mut Vec<PostTpFirstHit60sRecord>, slot: &Bg01Slot, ts: i64, eof: bool| {
        r.push(build_bg01_record(
            ArmId::M3CycleV2,
            "SOLUSDT",
            slot,
            ts,
            eof,
        ));
        Ok(())
    };

    trk.push_tp((0, 1), 1, Side::Long, t0, (ent, ex), 17.0);
    // Mid-only wrapper passes (0,0) BBO -> MUST NOT trigger any BG-04 barrier!
    trk.on_book_mid(1, ex + 25_000_000, t0 + SEC, |s, ts, e| {
        push_rec(&mut recs, s, ts, e)
    })?;
    // Wide spread BBO: bid = 99.96 (-4 bps, inside all corridors), ask = 100.50 (+50 bps), mid = 100.23 (+23 bps)
    trk.on_book_bbo_l5(
        1,
        (9_996_000_000, 10_050_000_000),
        10_023_000_000,
        (100 * E8_128, 100 * E8_128),
        t0 + 2 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    // Now bid = 100.09 (+9 bps) -> triggers tp_p4 (2_500ms) and tp_p8 (2_500ms), NOT tp_p12, NOT run_*
    trk.on_book_bbo_l5(
        1,
        (10_009_000_000, 10_010_000_000),
        10_009_500_000,
        (100 * E8_128, 100 * E8_128),
        t0 + 2 * SEC + 500 * MS,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    // Now bid = 99.94 (-6 bps) -> triggers run_5_15 == MinusA at 4_000ms
    trk.on_book_bbo_l5(
        1,
        (9_994_000_000, 9_995_000_000),
        9_994_500_000,
        (100 * E8_128, 100 * E8_128),
        t0 + 4 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    // Now bid = 100.16 (+16 bps) -> triggers tp_p12 == HitUp, run_8_15 == PlusB, run_10_15 == PlusB at 5_000ms
    trk.on_book_bbo_l5(
        1,
        (10_016_000_000, 10_017_000_000),
        10_016_500_000,
        (100 * E8_128, 100 * E8_128),
        t0 + 5 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    // Now bid = 99.82 (-18 bps) -> triggers run_10_20 == MinusA at 6_000ms!
    trk.on_book_bbo_l5(
        1,
        (9_982_000_000, 9_983_000_000),
        9_982_500_000,
        (333 * E8_128, 444 * E8_128),
        t0 + 6 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    trk.on_book_bbo_l5(
        1,
        (10_000_000_000, 10_001_000_000),
        10_000_500_000,
        (100 * E8_128, 100 * E8_128),
        t0 + 60 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    check(recs.len() == 1, "expected 1 finished Long BG-01 record")?;
    let lr = &recs[0];
    check(
        lr.tp_p4_hit == Bg04TpPassOutcome::HitUp
            && lr.tp_p4_ms == 2_500
            && lr.tp_p8_hit == Bg04TpPassOutcome::HitUp
            && lr.tp_p8_ms == 2_500
            && lr.tp_p12_hit == Bg04TpPassOutcome::HitUp
            && lr.tp_p12_ms == 5_000
            && lr.run_5_15_hit == Bg04CorridorOutcome::MinusA
            && lr.run_5_15_ms == 4_000
            && lr.run_8_15_hit == Bg04CorridorOutcome::PlusB
            && lr.run_8_15_ms == 5_000
            && lr.run_10_15_hit == Bg04CorridorOutcome::PlusB
            && lr.run_10_15_ms == 5_000
            && lr.run_10_20_hit == Bg04CorridorOutcome::MinusA
            && lr.run_10_20_ms == 6_000
            && lr.first_hit_10_20 == FirstHit1020::Minus10
            && lr.first_hit_ms == lr.run_10_20_ms,
        &format!("Long BG-04 mismatch: {lr:?}"),
    )?;

    // Revert-to-entry HitEntry scenario (tp_p4 = HitUp at +5bps, then drops <= entry before +8/+12)
    recs.clear();
    trk.push_tp((0, 4), 4, Side::Long, t0, (ent, ex), 17.0);
    trk.on_book_bbo_l5(
        4,
        (10_005_000_000, 10_006_000_000),
        10_005_500_000,
        (50 * E8_128, 50 * E8_128),
        t0 + SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    trk.on_book_bbo_l5(
        4,
        (ent, ent + 10_000),
        ent + 5_000,
        (50 * E8_128, 50 * E8_128),
        t0 + 2 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    trk.on_book_bbo_l5(
        4,
        (ex, ex + 10_000),
        ex + 5_000,
        (50 * E8_128, 50 * E8_128),
        t0 + 60 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    let hr = &recs[0];
    check(
        hr.tp_p4_hit == Bg04TpPassOutcome::HitUp
            && hr.tp_p4_ms == 1_000
            && hr.tp_p8_hit == Bg04TpPassOutcome::HitEntry
            && hr.tp_p8_ms == 2_000
            && hr.tp_p12_hit == Bg04TpPassOutcome::HitEntry
            && hr.tp_p12_ms == 2_000,
        &format!("HitEntry BG-04 mismatch: {hr:?}"),
    )?;

    // Short scenario: entry=100.17, exit=100.00. Wide spread where mid=-23bps (+23 fav) while ask=+4bps adverse!
    recs.clear();
    let ent_s = 10_017_000_000_i64;
    trk.push_tp((0, 2), 2, Side::Short, t0, (ent_s, ex), 17.0);
    trk.on_book_bbo_l5(
        2,
        (9_950_000_000, 10_004_000_000),
        9_977_000_000,
        (200 * E8_128, 300 * E8_128),
        t0 + SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    // ask drops to 99.78 (+22 bps favorable for Short) -> hits all tp_p* HitUp and all run_* PlusB, ZERO stop10!
    trk.on_book_bbo_l5(
        2,
        (9_977_000_000, 9_978_000_000),
        9_977_500_000,
        (200 * E8_128, 300 * E8_128),
        t0 + 3 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    trk.on_book_bbo_l5(
        2,
        (9_999_000_000, 10_000_000_000),
        9_999_500_000,
        (200 * E8_128, 300 * E8_128),
        t0 + 60 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    check(recs.len() == 1, "expected 1 finished Short BG-01 record")?;
    let sr = &recs[0];
    check(
        sr.tp_p4_hit == Bg04TpPassOutcome::HitUp
            && sr.tp_p8_hit == Bg04TpPassOutcome::HitUp
            && sr.tp_p12_hit == Bg04TpPassOutcome::HitUp
            && sr.tp_p12_ms == 3_000
            && sr.run_5_15_hit == Bg04CorridorOutcome::PlusB
            && sr.run_8_15_hit == Bg04CorridorOutcome::PlusB
            && sr.run_10_15_hit == Bg04CorridorOutcome::PlusB
            && sr.run_10_20_hit == Bg04CorridorOutcome::PlusB
            && sr.run_10_20_ms == 3_000
            && sr.first_hit_10_20 == FirstHit1020::Plus20
            && sr.first_hit_ms == 3_000
            && sr.stop10_hit_spread_bps.is_none()
            && sr.stop10_hit_same_l5_e8.is_none(),
        &format!("Short BG-04 PlusB mismatch: {sr:?}"),
    )?;

    // Timeout scenario (flat ask/bid) -> all Timeout with ms=60000
    recs.clear();
    trk.push_tp((0, 3), 3, Side::Long, t0, (ent, ex), 17.0);
    trk.on_book_bbo_l5(
        3,
        (ex, ex + 10_000),
        ex + 5_000,
        (10 * E8_128, 10 * E8_128),
        t0 + 60 * SEC,
        |s, ts, e| push_rec(&mut recs, s, ts, e),
    )?;
    let tr = &recs[0];
    check(
        tr.tp_p4_hit == Bg04TpPassOutcome::Timeout
            && tr.tp_p8_hit == Bg04TpPassOutcome::Timeout
            && tr.tp_p12_hit == Bg04TpPassOutcome::Timeout
            && tr.tp_p4_ms == BG01_TIMEOUT_MS
            && tr.tp_p8_ms == BG01_TIMEOUT_MS
            && tr.tp_p12_ms == BG01_TIMEOUT_MS
            && tr.run_5_15_hit == Bg04CorridorOutcome::Timeout
            && tr.run_8_15_hit == Bg04CorridorOutcome::Timeout
            && tr.run_10_15_hit == Bg04CorridorOutcome::Timeout
            && tr.run_10_20_hit == Bg04CorridorOutcome::Timeout
            && tr.run_5_15_ms == BG01_TIMEOUT_MS
            && tr.run_10_20_ms == BG01_TIMEOUT_MS
            && tr.first_hit_10_20 == FirstHit1020::Timeout
            && tr.first_hit_ms == BG01_TIMEOUT_MS,
        &format!("Timeout BG-04 mismatch: {tr:?}"),
    )?;
    Ok(())
}

#[test]
fn point5_bg05_closed_form_tfi_sigma15m_er5m_opp_l5_zero_lookahead() -> TestResult {
    check(
        size_of::<ExitMicroSnap>() == 48,
        &format!(
            "ExitMicroSnap size must be 48, got {}",
            size_of::<ExitMicroSnap>()
        ),
    )?;

    // 1. Unit closed-form on SymbolBg05State
    let mut bg = SymbolBg05State::new();
    check(bg.tfi_10s_at(10 * SEC) == 0.0, "zero vol must give TFI=0.0")?;
    bg.on_trade(10 * SEC, Side::Long, 30 * E8);
    bg.on_trade(15 * SEC, Side::Short, 10 * E8);
    // Inject future trade at 30s -> must be excluded at 20s and 20s+1ns (zero lookahead)
    bg.on_trade(30 * SEC, Side::Long, 999 * E8);
    check(
        (bg.tfi_10s_at(20 * SEC) - 0.5).abs() < 1e-5,
        &format!("inclusive 10s boundary failed: {}", bg.tfi_10s_at(20 * SEC)),
    )?;
    check(
        (bg.tfi_10s_at(20 * SEC + 1) + 1.0).abs() < 1e-5,
        &format!("10s+1ns exclusion failed: {}", bg.tfi_10s_at(20 * SEC + 1)),
    )?;

    // sigma_15m_bps warmup (< 16) -> 0.0, then 16th minute with exact geometric return r = 0.001
    let r = 0.001_f64;
    for m in 0..16_i64 {
        let px = ((100.0 * (r * m as f64).exp()) * E8 as f64).round() as i64;
        bg.on_book((m + 1) * MIN, &[[px, E8]], &[[px, E8]], 0, 0);
        if m < 15 {
            check(
                bg.sigma_15m_bps() == 0.0,
                &format!("sigma_15m warmup failed at m={m}"),
            )?;
        }
        if m < 5 {
            check(bg.er_5m() == 0.0, &format!("er_5m warmup failed at m={m}"))?;
        }
    }
    let exp_sig = (15.0_f64.sqrt() * r * 10_000.0) as f32;
    check(
        (bg.sigma_15m_bps() - exp_sig).abs() < 0.05,
        &format!(
            "sigma_15m mismatch got={} exp={exp_sig}",
            bg.sigma_15m_bps()
        ),
    )?;

    // Flat 6 bars -> er_5m == 0.0 (denom == 0)
    let mut bg_flat = SymbolBg05State::new();
    for m in 0..6_i64 {
        bg_flat.on_book((m + 1) * MIN, &[[100 * E8, E8]], &[[100 * E8, E8]], 0, 0);
    }
    check(bg_flat.er_5m() == 0.0, "flat 6 bars must give er_5m=0.0")?;

    // Zigzag 6 bars: 100, 102, 100, 102, 100, 101 -> net=1, path=9 -> ER=1/9
    let mut bg_zz = SymbolBg05State::new();
    for (m, p) in [100_i64, 102, 100, 102, 100, 101].into_iter().enumerate() {
        bg_zz.on_book(
            (m as i64 + 1) * MIN,
            &[[p * E8, E8]],
            &[[p * E8, E8]],
            111 * E8_128,
            222 * E8_128,
        );
    }
    check(
        (bg_zz.er_5m() - (1.0_f32 / 9.0)).abs() < 1e-5,
        &format!("er_5m zigzag mismatch: {}", bg_zz.er_5m()),
    )?;
    check(
        bg_zz.opp_l5_e8(Side::Long) == 222 * E8_128 && bg_zz.opp_l5_e8(Side::Short) == 111 * E8_128,
        "opp_l5_e8 side mapping mismatch",
    )?;

    // 2. SignalEngine routing (both Bybit Trade & Binance OracleTrade + BookL2) -> capture_exit_micro_snap
    let mut se = SignalEngine::new();
    let t_s = 100 * SEC;
    se.on_event(&ev_book_l5(
        t_s,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        10 * E8,
        10 * E8,
        (321 * E8_128, 654 * E8_128),
    ));
    se.on_event(&ev_trade(
        t_s + 2 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        30 * E8,
    ));
    se.on_event(&ev_otrade(
        t_s + 5 * SEC,
        "SOLUSDT",
        Side::Short,
        100 * E8,
        10 * E8,
    ));
    let snap_l = capture_exit_micro_snap(se.symbol_state("SOLUSDT"), Side::Long, t_s + 8 * SEC);
    let snap_s = capture_exit_micro_snap(se.symbol_state("SOLUSDT"), Side::Short, t_s + 8 * SEC);
    check(
        (snap_l.exit_tfi_10s - 0.5).abs() < 1e-5
            && snap_l.exit_opp_l5_e8 == 654 * E8_128
            && snap_s.exit_opp_l5_e8 == 321 * E8_128,
        &format!("SignalEngine BG-05 snap mismatch: L={snap_l:?} S={snap_s:?}"),
    )?;
    Ok(())
}

#[test]
fn point6_bg06_queue_wait_ms_and_stop10_spread_same_l5_capture_and_null() -> TestResult {
    // 1. Unit exit_queue_wait_ms table
    check(
        resolve_exit_queue_wait_ms(ExitReason::TakeProfitSv, false, 1_234) == 1_234
            && resolve_exit_queue_wait_ms(ExitReason::TakeProfitSv, true, 1_234) == 0
            && resolve_exit_queue_wait_ms(ExitReason::PruneAntiStub, false, 500) == 0
            && resolve_exit_queue_wait_ms(ExitReason::PruneEmergency, true, 500) == 0
            && resolve_exit_queue_wait_ms(ExitReason::CycleFlushV2, true, 500) == 0
            && resolve_exit_queue_wait_ms(ExitReason::IsolatedLiquidation, true, 500) == 0
            && resolve_exit_queue_wait_ms(ExitReason::EndOfStreamMtm, true, 500) == 0,
        "resolve_exit_queue_wait_ms contract failed",
    )?;

    // 2. E2E passive Maker TakeProfitSv (exit_queue_wait_ms > 0) + BG-06 stop10 capture vs null
    let dir = TempDirGuard::new("p6_bg06_e2e")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M3_V2_POLICY],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_all_24_specs(&mut run)?;

    let px = 100 * E8;
    let tk = 100_000;
    let tp_px = px + (px * 16) / 10_000;

    // Trade 1 (SOLUSDT): passive Maker TP rests 2500ms -> fills via Trade; post-60s hits -12 bps FIRST at Tick A, then -20 bps at Tick B
    let t_open1 = open_long_clean(&mut run, 10 * SEC, "SOLUSDT", px, tk, 1_000 * E8)?;
    run.process_event(&ev_book(
        t_open1 + 2_500 * MS,
        "SOLUSDT",
        tp_px - tk,
        tp_px,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let t_tp1 = t_open1 + 2_500 * MS + 10 * MS;
    run.process_event(&ev_trade(t_tp1, "SOLUSDT", Side::Long, tp_px, 10_000 * E8))?;

    let bid_a = 10_004_000_000_i64; // (100.04 - 100.16) / 100.16 = -11.98 bps <= -10
    let ask_a = 10_010_000_000_i64;
    let exp_sp_a = (2e4 * (ask_a - bid_a) as f64 / (ask_a + bid_a) as f64) as f32;
    let l5_same_a = 777 * E8_128;
    run.process_event(&ev_book_l5(
        t_tp1 + 3 * SEC,
        "SOLUSDT",
        bid_a,
        ask_a,
        100 * E8,
        100 * E8,
        (l5_same_a, 999 * E8_128),
    ))?;
    run.process_event(&ev_book_l5(
        t_tp1 + 6 * SEC,
        "SOLUSDT",
        9_990_000_000,
        10_020_000_000,
        100 * E8,
        100 * E8,
        (111 * E8_128, 888 * E8_128),
    ))?;
    run.process_event(&ev_book_l5(
        t_tp1 + 60 * SEC,
        "SOLUSDT",
        tp_px,
        tp_px + tk,
        100 * E8,
        100 * E8,
        (100 * E8_128, 100 * E8_128),
    ))?;

    // Trade 2 (DOGEUSDT): passive Maker TP where post-60s NEVER hits -10 bps -> stop10 JSON must be null
    let t_open2 = open_long_clean(&mut run, t_tp1 + 130 * SEC, "DOGEUSDT", px, tk, 1_000 * E8)?;
    run.process_event(&ev_book(
        t_open2 + 1_500 * MS,
        "DOGEUSDT",
        tp_px - tk,
        tp_px,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let t_tp2 = t_open2 + 1_500 * MS + 10 * MS;
    run.process_event(&ev_trade(t_tp2, "DOGEUSDT", Side::Long, tp_px, 10_000 * E8))?;
    run.process_event(&ev_book_l5(
        t_tp2 + 5 * SEC,
        "DOGEUSDT",
        tp_px - 2_000_000,
        tp_px - 1_000_000,
        100 * E8,
        100 * E8,
        (50 * E8_128, 50 * E8_128),
    ))?;
    run.process_event(&ev_book_l5(
        t_tp2 + 60 * SEC,
        "DOGEUSDT",
        tp_px,
        tp_px + tk,
        100 * E8,
        100 * E8,
        (50 * E8_128, 50 * E8_128),
    ))?;

    // Trade 3 (AVAXUSDT): PruneAntiStub (<15% fill, >30m) -> exit_queue_wait_ms == 0
    let t_open3 = open_long_clean(&mut run, t_tp2 + 130 * SEC, "AVAXUSDT", px, tk, 4_000_000)?;
    run.process_event(&ev_book(
        t_open3 + 31 * MIN,
        "AVAXUSDT",
        9_730_000_000,
        9_730_100_000,
        100 * E8,
        100 * E8,
    ))?;
    run.process_event(&ev_book(
        t_open3 + 32 * MIN + SEC,
        "AVAXUSDT",
        9_730_000_000,
        9_730_100_000,
        100 * E8,
        100 * E8,
    ))?;

    // Trade 4 (LINKUSDT): IsolatedLiquidation -> exit_queue_wait_ms == 0
    let t_open4 = open_long_clean(&mut run, t_open3 + 34 * MIN, "LINKUSDT", px, tk, 1_000 * E8)?;
    run.process_event(&ev_book(
        t_open4 + 5 * SEC,
        "LINKUSDT",
        80 * E8,
        80 * E8 + tk,
        100 * E8,
        100 * E8,
    ))?;

    // Trade 5 (UNIUSDT): left open -> EndOfStreamMtm exit_queue_wait_ms == 0
    let _ = open_long_clean(&mut run, t_open4 + 130 * SEC, "UNIUSDT", px, tk, 1_000 * E8)?;

    let mut closed_mem: Vec<ClosedTradeRecord> = Vec::new();
    let sum = run.finish_with(0, &mut |tr| {
        closed_mem.push(tr.clone());
        Ok(())
    })?;
    check(sum.global_max_abs_drift_e8 == 0, "point6 E2E drift != 0")?;

    let raw_trades = read_raw_jsonl(&dir.0.join("M3_CycleV2").join("trades.jsonl"))?;
    let sol_tr = raw_trades
        .iter()
        .find(|t| t["symbol"] == "SOLUSDT")
        .ok_or("SOLUSDT trade")?;
    let doge_tr = raw_trades
        .iter()
        .find(|t| t["symbol"] == "DOGEUSDT")
        .ok_or("DOGEUSDT trade")?;
    let avax_tr = raw_trades
        .iter()
        .find(|t| t["symbol"] == "AVAXUSDT")
        .ok_or("AVAXUSDT trade")?;
    let link_tr = raw_trades
        .iter()
        .find(|t| t["symbol"] == "LINKUSDT")
        .ok_or("LINKUSDT trade")?;
    let uni_tr = raw_trades
        .iter()
        .find(|t| t["symbol"] == "UNIUSDT")
        .ok_or("UNIUSDT trade")?;
    check(
        sol_tr["exit_queue_wait_ms"]
            .as_u64()
            .is_some_and(|w| w >= 2_500)
            && doge_tr["exit_queue_wait_ms"]
                .as_u64()
                .is_some_and(|w| w >= 1_500)
            && avax_tr["exit_reason"] == "PruneAntiStub"
            && avax_tr["exit_queue_wait_ms"] == 0
            && link_tr["exit_reason"] == "IsolatedLiquidation"
            && link_tr["exit_queue_wait_ms"] == 0
            && uni_tr["exit_reason"] == "EndOfStreamMtm"
            && uni_tr["exit_queue_wait_ms"] == 0,
        &format!(
            "exit_queue_wait_ms check failed: sol={} avax={} link={} uni={}",
            sol_tr, avax_tr, link_tr, uni_tr
        ),
    )?;

    let evs = read_raw_jsonl(&dir.0.join("M3_CycleV2").join("events.jsonl"))?;
    let bg_sol = evs
        .iter()
        .find(|e| e["event_type"] == "post_tp_first_hit_60s" && e["symbol"] == "SOLUSDT")
        .ok_or("SOLUSDT BG-01")?;
    let bg_doge = evs
        .iter()
        .find(|e| e["event_type"] == "post_tp_first_hit_60s" && e["symbol"] == "DOGEUSDT")
        .ok_or("DOGEUSDT BG-01")?;
    let sp_got = bg_sol["stop10_hit_spread_bps"]
        .as_f64()
        .ok_or("stop10_hit_spread_bps")?;
    check(
        (sp_got as f32 - exp_sp_a).abs() < 1e-3
            && bg_sol["stop10_hit_same_l5_e8"].as_i64() == Some(777 * E8),
        &format!("stop10 first-tick capture mismatch: got={bg_sol}, exp_sp={exp_sp_a}"),
    )?;
    check(
        bg_doge["stop10_hit_spread_bps"] == serde_json::Value::Null
            && bg_doge["stop10_hit_same_l5_e8"] == serde_json::Value::Null,
        &format!("unhit stop10 must serialize explicit null: {bg_doge}"),
    )?;
    Ok(())
}

#[test]
fn point6b_cycle_flush_v2_exit_queue_wait_ms_is_zero() -> TestResult {
    let dir = TempDirGuard::new("p6b_cf_qwait")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        4.0,
        60,
        vec![&M3_V2_POLICY],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_all_24_specs(&mut run)?;

    let t0 = 10 * SEC;
    let mut t = t0;
    for _ in 0..45 {
        let (t_next, _) = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        t = t_next;
    }
    let t_red = open_long_clean(
        &mut run,
        t0 + HOUR_24 - 40 * MIN,
        "AVAXUSDT",
        100 * E8,
        100_000,
        100_000_000,
    )?;
    run.process_event(&ev_book(
        t_red + 2 * SEC,
        "AVAXUSDT",
        9_960_000_000,
        9_960_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t0 + HOUR_24 + 5 * SEC,
        "AVAXUSDT",
        9_960_000_000,
        9_960_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t0 + HOUR_24 + 5 * SEC + 10 * MS,
        "AVAXUSDT",
        9_960_000_000,
        9_960_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let sum = run.finish(0)?;
    check(
        sum.global_max_abs_drift_e8 == 0,
        "CycleFlushV2 qwait drift != 0",
    )?;
    let raw_trades = read_raw_jsonl(&dir.0.join("M3_CycleV2").join("trades.jsonl"))?;
    let cf_tr = raw_trades
        .iter()
        .find(|tr| tr["symbol"] == "AVAXUSDT" && tr["exit_reason"] == "CycleFlushV2")
        .ok_or("expected AVAXUSDT CycleFlushV2 trade")?;
    check(
        cf_tr["exit_queue_wait_ms"] == 0,
        &format!("CycleFlushV2 exit_queue_wait_ms != 0: {cf_tr}"),
    )?;
    Ok(())
}

#[test]
fn point6c_vault_typed_serde_roundtrip_exposes_no_i128_flatten_or_tag_failure() -> TestResult {
    let dir = TempDirGuard::new("p6c_vault_serde")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M3_V2_POLICY],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_all_24_specs(&mut run)?;
    let (_, t_close) =
        push_long_tp_win(&mut run, 10 * SEC, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    let tp_px = 100 * E8 + 16_000_000;
    run.process_event(&ev_book_l5(
        t_close + 60 * SEC,
        "SOLUSDT",
        tp_px,
        tp_px + 100_000,
        100 * E8,
        100 * E8,
        (100 * E8_128, 100 * E8_128),
    ))?;
    let _ = run.finish(0)?;

    for ln in fs::read_to_string(dir.0.join("M3_CycleV2/trades.jsonl"))?
        .lines()
        .filter(|l| !l.trim().is_empty())
    {
        let _: VaultTradeRecord = serde_json::from_str(ln)?;
    }
    for ln in fs::read_to_string(dir.0.join("M3_CycleV2/events.jsonl"))?
        .lines()
        .filter(|l| !l.trim().is_empty())
    {
        let _: VaultEventRecord = serde_json::from_str(ln)?;
    }
    Ok(())
}
