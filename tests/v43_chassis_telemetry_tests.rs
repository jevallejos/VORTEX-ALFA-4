#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

use vortex_alfa::application::ablation_bg01_tracker::{
    Bg01Slot, FirstHit1020, PostTpFirstHit60sRecord, BG01_RING_CAP,
};
use vortex_alfa::application::ablation_flight_recorder::{
    FlightBlackboxRecord, FlightRecorder, FlightSample1s, FlightTrigger,
};
use vortex_alfa::application::ablation_market_1m::{
    Market1mRecord, MarketBar1mSlot, SlotVetoDedup,
};
use vortex_alfa::application::ablation_runner::{AblationRunner, ClosedTradeRecord, M_CUM_REF};
use vortex_alfa::application::ablation_trade_traj::TradeTrajectory5;
use vortex_alfa::application::ablation_v43_sensors::{
    parse_statm_resident_kib, read_engine_rss_kib, EntryMicroSnap, ExitMicroSnap, QueueFillRealism,
    TpCeilingDiag,
};
use vortex_alfa::application::ablation_vault_types::{VaultEventRecord, VaultTradeRecord};
use vortex_alfa::domain::arms::fortress_v3_variants::{
    M1_FORTRESS_V3_POLICY, M4_FORTRESS_V3_POLICY,
};
use vortex_alfa::domain::arms::m1_cycle_variants::M1_V1_POLICY;
use vortex_alfa::domain::arms::m4_cycle_variants::M4_V1_POLICY;
use vortex_alfa::domain::arms::m4_m2_steroids_18::M4_POLICY;
use vortex_alfa::domain::arms::policy_for;
use vortex_alfa::domain::arms::universes::{all_v13_tradeable_union, ORACLE_SYMBOL};
use vortex_alfa::domain::signals::ablation_types::{ArmId, CapitalTier, ExitReason, LiveEvent};
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;
const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;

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
    ev_book_l5(t, sym, (bid, ask, bq, aq), (0, 0))
}

fn ev_book_l5(
    t: i64,
    sym: &str,
    (bid, ask, bq, aq): (i64, i64, i64, i64),
    (bid_l5_e8, ask_l5_e8): (i128, i128),
) -> LiveEvent {
    LiveEvent::BookL2 {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        bids: vec![[bid, bq]],
        asks: vec![[ask, aq]],
        bid_l5_e8,
        ask_l5_e8,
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

fn ev_funding(
    t: i64,
    sym: &str,
    fr: f64,
    mark_px_e8: i64,
    index_px_e8: i64,
    is_settlement: bool,
) -> LiveEvent {
    LiveEvent::FundingTick {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        funding_rate: fr,
        next_funding_ns: t + 8 * 3_600 * SEC,
        mark_price_e8: mark_px_e8,
        index_price_e8: index_px_e8,
        is_settlement,
    }
}

fn sym_tick(sym: &str) -> i64 {
    if sym == "ZETAUSDT" || sym == "1000PEPEUSDT" {
        10_000
    } else {
        100_000
    }
}

fn seed_24_specs(run: &mut AblationRunner) -> TestResult {
    run.process_event(&ev_spec(1, ORACLE_SYMBOL, 100_000, 10_000_000))?;
    for (idx, sym) in all_v13_tradeable_union().iter().enumerate() {
        run.process_event(&ev_spec((idx as i64) + 2, sym, sym_tick(sym), 1_000_000))?;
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

fn seed_sigma_step(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    jump_bps: i64,
) -> Result<i64, Box<dyn Error>> {
    let bq0 = 1_000 * E8;
    let jump = ((px * jump_bps) / 10_000).max(tick);
    for ev in [
        ev_obbo(t0, sym, px, px + tick),
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
    ] {
        run.process_event(&ev)?;
    }
    Ok(t0 + 2 * SEC)
}

fn open_side(
    run: &mut AblationRunner,
    (t0, sym, side): (i64, &str, Side),
    (px, tick, fill_qty, jump_bps): (i64, i64, i64, i64),
) -> Result<(i64, i64), Box<dyn Error>> {
    let ts = seed_sigma_step(run, t0, sym, px, tick, jump_bps)?;
    let (bq0, bq1, obump) = (1_000 * E8, 10_000 * E8, (px / 250).max(tick));
    let t = ts + 3 * SEC;
    let t_fill = t + 80 * MS;
    let (ob_px, tr_side, bq_book, aq_book, fill_tr_side, fill_px) = match side {
        Side::Long => (px + obump, Side::Long, bq1, E8, Side::Short, px),
        Side::Short => (px - obump, Side::Short, E8, bq1, Side::Long, px + tick),
    };
    for ev in [
        ev_obbo(t + 5 * MS, sym, ob_px, ob_px + tick),
        ev_otrade(t + 10 * MS, sym, tr_side, ob_px, 500 * E8),
        ev_book(t + 20 * MS, sym, px, px + tick, bq_book, aq_book),
        ev_book(t + 75 * MS, sym, px, px + tick, bq_book, aq_book),
        ev_trade(t_fill, sym, fill_tr_side, fill_px, bq1 + fill_qty),
        ev_obbo(t + 140 * MS, sym, px, px + tick),
        ev_book(t + 140 * MS, sym, px, px + tick, bq0, bq0),
    ] {
        run.process_event(&ev)?;
    }
    Ok((t + 140 * MS, t_fill))
}

fn open_long(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<(i64, i64), Box<dyn Error>> {
    open_side(run, (t0, sym, Side::Long), (px, tick, fill_qty, 10))
}

fn open_short(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<(i64, i64), Box<dyn Error>> {
    open_side(run, (t0, sym, Side::Short), (px, tick, fill_qty, 10))
}

fn close_long_tp(
    run: &mut AblationRunner,
    t: i64,
    sym: &str,
    tp_px: i64,
    tick: i64,
) -> Result<i64, Box<dyn Error>> {
    run.process_event(&ev_book(
        t,
        sym,
        tp_px - 2 * tick,
        tp_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_trade(
        t + SEC,
        sym,
        Side::Long,
        tp_px + tick,
        10_000 * E8,
    ))?;
    Ok(t + SEC)
}

fn fire_single_signal_veto(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
) -> Result<i64, Box<dyn Error>> {
    let ts = seed_sigma_step(run, t0, sym, px, tick, 10)?;
    let (bq0, bq1, obump) = (1_000 * E8, 10_000 * E8, (px / 250).max(tick));
    let t = ts + 3 * SEC;
    let (ob_px, tr_side, bq_book, aq_book) = match side {
        Side::Long => (px + obump, Side::Long, bq1, E8),
        Side::Short => (px - obump, Side::Short, E8, bq1),
    };
    for ev in [
        ev_obbo(t + 5 * MS, sym, ob_px, ob_px + tick),
        ev_otrade(t + 10 * MS, sym, tr_side, ob_px, 500 * E8),
        ev_book(t + 20 * MS, sym, px, px + tick, bq_book, aq_book),
        ev_obbo(t + 25 * MS, sym, px, px + tick),
        ev_book(t + 30 * MS, sym, px, px + tick, bq0, bq0),
    ] {
        run.process_event(&ev)?;
    }
    Ok(t + 30 * MS)
}

fn read_jsonl<T: serde::de::DeserializeOwned>(path: &Path) -> Result<Vec<T>, Box<dyn Error>> {
    fs::read_to_string(path)?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| Ok(serde_json::from_str::<T>(l)?))
        .collect()
}

fn read_jsonl_values(path: &Path) -> Result<Vec<serde_json::Value>, Box<dyn Error>> {
    read_jsonl::<serde_json::Value>(path)
}

#[test]
fn test_struct_sizes_and_zero_alloc_invariants() -> TestResult {
    const _: () = assert!(size_of::<MarketBar1mSlot>() <= 256);
    const _: () = assert!(size_of::<MarketBar1mSlot>() == 240);
    const _: () = assert!(size_of::<EntryMicroSnap>() <= 48);
    const _: () = assert!(size_of::<EntryMicroSnap>() == 32);
    const _: () = assert!(size_of::<QueueFillRealism>() == 12);
    const _: () = assert!(size_of::<TradeTrajectory5>() <= 64);
    const _: () = assert!(size_of::<ExitMicroSnap>() == 16);
    const _: () = assert!(size_of::<TpCeilingDiag>() <= 16);
    const _: () = assert!(size_of::<TpCeilingDiag>() == 12);
    const _: () = assert!(size_of::<FlightSample1s>() <= 96);
    const _: () = assert!(size_of::<FlightSample1s>() == 72);
    const _: () = assert!(size_of::<Bg01Slot>() == 64);
    const _: () = assert!(size_of::<[Bg01Slot; BG01_RING_CAP]>() == 8192);
    const _: () = assert!(size_of::<[Bg01Slot; BG01_RING_CAP]>() <= 12288);

    check(
        size_of::<MarketBar1mSlot>() == 240 && size_of::<MarketBar1mSlot>() <= 256,
        &format!("MarketBar1mSlot size {}", size_of::<MarketBar1mSlot>()),
    )?;
    check(
        size_of::<EntryMicroSnap>() == 32 && size_of::<EntryMicroSnap>() <= 48,
        &format!("EntryMicroSnap size {}", size_of::<EntryMicroSnap>()),
    )?;
    check(
        size_of::<QueueFillRealism>() == 12,
        &format!("QueueFillRealism size {}", size_of::<QueueFillRealism>()),
    )?;
    check(
        size_of::<TradeTrajectory5>() <= 64,
        &format!("TradeTrajectory5 size {}", size_of::<TradeTrajectory5>()),
    )?;
    check(
        size_of::<ExitMicroSnap>() == 16,
        &format!("ExitMicroSnap size {}", size_of::<ExitMicroSnap>()),
    )?;
    check(
        size_of::<TpCeilingDiag>() == 12 && size_of::<TpCeilingDiag>() <= 16,
        &format!("TpCeilingDiag size {}", size_of::<TpCeilingDiag>()),
    )?;
    check(
        size_of::<FlightSample1s>() == 72 && size_of::<FlightSample1s>() <= 96,
        &format!("FlightSample1s size {}", size_of::<FlightSample1s>()),
    )?;
    check(
        size_of::<Bg01Slot>() == 64 && BG01_RING_CAP == 128,
        &format!(
            "Bg01Slot size {} cap {}",
            size_of::<Bg01Slot>(),
            BG01_RING_CAP
        ),
    )?;
    check(
        size_of::<[Bg01Slot; 128]>() == 8192 && size_of::<[Bg01Slot; 128]>() <= 12288,
        &format!("[Bg01Slot; 128] size {}", size_of::<[Bg01Slot; 128]>()),
    )?;

    let mut dedup = SlotVetoDedup::new();
    for bad_ts in [0_i64, -1, i64::MIN] {
        check(
            !dedup.should_emit(0, 0, 0, bad_ts),
            &format!("SlotVetoDedup::should_emit must return false on ts={bad_ts}"),
        )?;
    }
    check(
        dedup.should_emit(0, 0, 0, 100 * SEC)
            && !dedup.should_emit(0, 0, 0, 130 * SEC)
            && dedup.should_emit(0, 0, 0, 160 * SEC)
            && !dedup.should_emit(10, 0, 0, 100 * SEC)
            && !dedup.should_emit(0, 24, 0, 100 * SEC)
            && !dedup.should_emit(0, 0, 2, 100 * SEC),
        "SlotVetoDedup window / OOB bounds failed",
    )?;

    let mut runner = AblationRunner::new(0.0, u64::MAX);
    runner.process_event(&ev_spec(1, ORACLE_SYMBOL, 100_000, 10_000_000))?;
    let summary = runner.finish(0)?;
    check(
        summary.portfolios.len() == 44 && summary.global_max_abs_drift_e8 == 0,
        "AblationRunner::new(0.0, u64::MAX) summary mismatch",
    )?;
    Ok(())
}

fn build_rich_24_symbol_parity_stream() -> Vec<LiveEvent> {
    let union = all_v13_tradeable_union();
    let mut evs = vec![ev_spec(1, ORACLE_SYMBOL, 100_000, 10_000_000)];
    for (idx, &sym) in union.iter().enumerate() {
        evs.push(ev_spec((idx as i64) + 2, sym, sym_tick(sym), 1_000_000));
    }
    evs.push(ev_obbo(100, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8));
    evs.push(ev_otrade(
        101,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ));
    evs.push(ev_book(
        SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        10 * E8,
        10 * E8,
    ));
    for &sym in &union {
        let px = 100 * E8;
        let tk = sym_tick(sym);
        evs.push(ev_book(SEC, sym, px, px + tk, 10 * E8, 10 * E8));
        evs.push(ev_funding(SEC + 10 * MS, sym, 0.0001, px, px, false));
    }

    let push_open_partial = |out: &mut Vec<LiveEvent>,
                             t0: i64,
                             sym: &str,
                             side: Side,
                             px: i64,
                             tk: i64,
                             qty1: i64,
                             qty2: i64| {
        let (bq0, bq1, obump) = (1_000 * E8, 10_000 * E8, (px / 250).max(tk));
        let jump = (px / 1_000).max(tk);
        let t = t0 + 5 * SEC;
        let (ob_px, tr_side, bq_book, aq_book, fill_tr_side, fill_px) = match side {
            Side::Long => (px + obump, Side::Long, bq1, E8, Side::Short, px),
            Side::Short => (px - obump, Side::Short, E8, bq1, Side::Long, px + tk),
        };
        out.extend([
            ev_obbo(t0, sym, px, px + tk),
            ev_book(t0, sym, px, px + tk, bq0, bq0),
            ev_book(t0 + SEC, sym, px + jump, px + jump + tk, bq0, bq0),
            ev_book(t0 + 2 * SEC, sym, px, px + tk, bq0, bq0),
            ev_obbo(t0 + 2 * SEC, sym, px, px + tk),
            ev_obbo(t + 5 * MS, sym, ob_px, ob_px + tk),
            ev_otrade(t + 10 * MS, sym, tr_side, ob_px, 500 * E8),
            ev_book(t + 20 * MS, sym, px, px + tk, bq_book, aq_book),
            ev_book(t + 75 * MS, sym, px, px + tk, bq_book, aq_book),
            ev_trade(t + 80 * MS, sym, fill_tr_side, fill_px, bq1 + qty1),
            ev_trade(t + 90 * MS, sym, fill_tr_side, fill_px, qty2),
            ev_obbo(t + 140 * MS, sym, px, px + tk),
            ev_book(t + 140 * MS, sym, px, px + tk, bq0, bq0),
        ]);
        t + 140 * MS
    };

    let px = 100 * E8;
    let mut t = 5 * SEC;

    // 1. DOGEUSDT (all 11 arms): Long with partial fills, funding settlement, storm pulse, TakeProfitSv win
    t = push_open_partial(
        &mut evs,
        t,
        "DOGEUSDT",
        Side::Long,
        px,
        100_000,
        100_000_000,
        5_000 * E8,
    );
    evs.push(ev_funding(t + SEC, "DOGEUSDT", 0.0001, px, px, true));
    let storm_dip = px - (px * 48) / 10_000;
    evs.extend([
        ev_book(
            t + 2 * SEC,
            "DOGEUSDT",
            storm_dip,
            storm_dip + 100_000,
            1_000 * E8,
            1_000 * E8,
        ),
        ev_book(
            t + 3 * SEC,
            "DOGEUSDT",
            px,
            px + 100_000,
            1_000 * E8,
            1_000 * E8,
        ),
    ]);
    let tp_long = px + (px * 17) / 10_000;
    evs.extend([
        ev_book(
            t + 5 * SEC,
            "DOGEUSDT",
            tp_long - 200_000,
            tp_long + 100_000,
            1_000 * E8,
            1_000 * E8,
        ),
        ev_trade(
            t + 6 * SEC,
            "DOGEUSDT",
            Side::Long,
            tp_long + 100_000,
            10_000 * E8,
        ),
    ]);

    // 2. SOLUSDT (M3/M4) & ZETAUSDT (M1): Short with partial fills -> TakeProfitSv win
    t += 70 * SEC;
    let tp_short = px - (px * 18) / 10_000;
    for (sym, tk) in [("SOLUSDT", 100_000), ("ZETAUSDT", 10_000)] {
        let te = push_open_partial(
            &mut evs,
            t,
            sym,
            Side::Short,
            px,
            tk,
            100_000_000,
            5_000 * E8,
        );
        evs.extend([
            ev_book(
                te + 2 * SEC,
                sym,
                tp_short - tk,
                tp_short + 2 * tk,
                1_000 * E8,
                1_000 * E8,
            ),
            ev_trade(te + 3 * SEC, sym, Side::Short, tp_short - tk, 10_000 * E8),
        ]);
        t = te + 10 * SEC;
    }

    // 3. ADAUSDT (M3/M4), AAVEUSDT (M4), IOTXUSDT (M1): open Long/Short + funding -> EOF closes
    t += 65 * SEC;
    for (sym, sd) in [
        ("ADAUSDT", Side::Long),
        ("AAVEUSDT", Side::Short),
        ("IOTXUSDT", Side::Long),
    ] {
        let te = push_open_partial(&mut evs, t, sym, sd, px, 100_000, 5_000 * E8, 0);
        evs.push(ev_funding(te + 2 * SEC, sym, -0.00015, px, px, true));
        t = te + 5 * SEC;
    }

    evs.push(ev_book(
        t + 70 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        10 * E8,
        10 * E8,
    ));
    evs
}

#[test]
fn test_strategy_invariance_11x4_zero_drift_exact_parity() -> TestResult {
    let stream = build_rich_24_symbol_parity_stream();

    // (a) Vault disabled
    let mut r_no_vault = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    let mut tr_a: Vec<ClosedTradeRecord> = Vec::new();
    for ev in &stream {
        r_no_vault.process_event_with(ev, &mut |tr| {
            tr_a.push(tr.clone());
            Ok(())
        })?;
    }
    let sum_a = r_no_vault.finish_with(0, &mut |tr| {
        tr_a.push(tr.clone());
        Ok(())
    })?;

    // (b) Vault enabled with post_close_telemetry = false
    let dir_b = TempDirGuard::new("v43_invariance_b")?;
    let mut r_b = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    r_b.enable_vaults_with_options(&dir_b.0, false)?;
    let mut tr_b: Vec<ClosedTradeRecord> = Vec::new();
    for ev in &stream {
        r_b.process_event_with(ev, &mut |tr| {
            tr_b.push(tr.clone());
            Ok(())
        })?;
    }
    let sum_b = r_b.finish_with(0, &mut |tr| {
        tr_b.push(tr.clone());
        Ok(())
    })?;

    // (c) Vault enabled with post_close_telemetry = true
    let dir_c = TempDirGuard::new("v43_invariance_c")?;
    let mut r_c = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    r_c.enable_vaults_with_options(&dir_c.0, true)?;
    let mut tr_c: Vec<ClosedTradeRecord> = Vec::new();
    for ev in &stream {
        r_c.process_event_with(ev, &mut |tr| {
            tr_c.push(tr.clone());
            Ok(())
        })?;
    }
    let sum_c = r_c.finish_with(0, &mut |tr| {
        tr_c.push(tr.clone());
        Ok(())
    })?;

    check(
        !tr_a.is_empty() && tr_a == tr_b && tr_b == tr_c,
        "ClosedTradeRecord parity failed",
    )?;
    check(
        sum_a.m_cum_ref == M_CUM_REF
            && M_CUM_REF == 329
            && sum_b.m_cum_ref == 329
            && sum_c.m_cum_ref == 329
            && sum_a.global_max_abs_drift_e8 == 0
            && sum_b.global_max_abs_drift_e8 == 0
            && sum_c.global_max_abs_drift_e8 == 0
            && sum_a.portfolios.len() == 44
            && sum_b.portfolios.len() == 44
            && sum_c.portfolios.len() == 44,
        "44 portfolios / m_cum_ref==329 / zero drift invariant failed",
    )?;

    for ((pa, pb), pc) in sum_a
        .portfolios
        .iter()
        .zip(sum_b.portfolios.iter())
        .zip(sum_c.portfolios.iter())
    {
        let fields_eq =
            |x: &vortex_alfa::domain::signals::ablation_types::ArmMetricsSnapshot,
             y: &vortex_alfa::domain::signals::ablation_types::ArmMetricsSnapshot| {
                x.arm == y.arm
                    && x.tier == y.tier
                    && x.trades_closed == y.trades_closed
                    && x.wins == y.wins
                    && x.losses == y.losses
                    && x.wallet_e8 == y.wallet_e8
                    && x.equity_mtm_e8 == y.equity_mtm_e8
                    && x.realized_net_e8 == y.realized_net_e8
                    && x.fees_e8 == y.fees_e8
                    && x.funding_e8 == y.funding_e8
                    && x.liquidations_count == y.liquidations_count
                    && x.queue_aborts_count == y.queue_aborts_count
                    && x.veto_breakdown == y.veto_breakdown
                    && x == y
            };
        check(
            fields_eq(pa, pb) && fields_eq(pb, pc) && pa.trades_closed > 0,
            &format!(
                "exact bit-for-bit portfolio parity failed for {:?}/{:?}",
                pa.arm, pa.tier
            ),
        )?;
    }
    Ok(())
}

#[test]
fn test_bv01_l5_depth_and_carryover_honest_null() -> TestResult {
    let legacy_json = r#"{"type":"BookL2","recv_ns":1000,"exch_ns":1000,"symbol":"SOLUSDT","bids":[[10000000000,100000000]],"asks":[[10000100000,100000000]]}"#;
    let normal_json = r#"{"type":"BookL2","recv_ns":2000,"exch_ns":2000,"symbol":"SOLUSDT","bids":[[10000000000,100000000]],"asks":[[10000100000,100000000]],"bid_l5_e8":123456789,"ask_l5_e8":987654321}"#;
    let huge_u64_gt_i64_json = format!(
        r#"{{"type":"BookL2","recv_ns":3000,"exch_ns":3000,"symbol":"SOLUSDT","bids":[[10000000000,100000000]],"asks":[[10000100000,100000000]],"bid_l5_e8":{},"ask_l5_e8":{}}}"#,
        i128::from(i64::MAX) + 7,
        u64::MAX
    );

    let ev_leg: LiveEvent = serde_json::from_str(legacy_json)?;
    let ev_norm: LiveEvent = serde_json::from_str(normal_json)?;
    let ev_u64: LiveEvent = serde_json::from_str(&huge_u64_gt_i64_json)?;

    check(
        matches!(
            ev_leg,
            LiveEvent::BookL2 {
                bid_l5_e8: 0,
                ask_l5_e8: 0,
                ..
            }
        ),
        "legacy BookL2 without L5 fields must default to 0",
    )?;
    check(
        matches!(
            ev_norm,
            LiveEvent::BookL2 {
                bid_l5_e8: 123_456_789,
                ask_l5_e8: 987_654_321,
                ..
            }
        ),
        "normal L5 BookL2 fields mismatch",
    )?;
    check(
        matches!(
            ev_u64,
            LiveEvent::BookL2 { bid_l5_e8, ask_l5_e8, .. }
            if bid_l5_e8 == i128::from(i64::MAX) + 7 && ask_l5_e8 == i128::from(u64::MAX)
        ),
        "u64 > i64::MAX L5 BookL2 deserialization mismatch",
    )?;

    let dir = TempDirGuard::new("v43_bv01_l5")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M4_POLICY],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    for s in [ORACLE_SYMBOL, "SOLUSDT", "ADAUSDT"] {
        run.process_event(&ev_spec(1, s, 100_000, 1_000_000))?;
    }

    // Minute 1: SOLUSDT receives varying L5 sums
    run.process_event(&ev_book_l5(
        2 * SEC,
        "SOLUSDT",
        (100 * E8, 100 * E8 + 100_000, 10 * E8, 10 * E8),
        (5_000 * E8_128, 9_000 * E8_128),
    ))?;
    run.process_event(&ev_book_l5(
        3 * SEC,
        "SOLUSDT",
        (100 * E8, 100 * E8 + 100_000, 10 * E8, 10 * E8),
        (2_500 * E8_128, 12_000 * E8_128),
    ))?;
    run.process_event(&ev_book_l5(
        4 * SEC,
        "SOLUSDT",
        (100 * E8, 100 * E8 + 100_000, 10 * E8, 10 * E8),
        (7_000 * E8_128, 4_200 * E8_128),
    ))?;
    // Advance clock to emit Minute 1 pulse at 62s, then Minute 2 pulse at 122s (0 SOLUSDT ticks in Minute 2)
    run.process_event(&ev_book_l5(
        62 * SEC,
        "ADAUSDT",
        (10 * E8, 10 * E8 + 100_000, 5 * E8, 5 * E8),
        (1_000 * E8_128, 1_500 * E8_128),
    ))?;
    run.process_event(&ev_book_l5(
        122 * SEC,
        "ADAUSDT",
        (10 * E8, 10 * E8 + 100_000, 5 * E8, 5 * E8),
        (1_100 * E8_128, 1_600 * E8_128),
    ))?;
    run.finish(0)?;

    let mkt: Vec<Market1mRecord> = read_jsonl(&dir.0.join("market_1m.jsonl"))?;
    let raw_mkt = read_jsonl_values(&dir.0.join("market_1m.jsonl"))?;
    check(
        mkt.len() >= 2 && raw_mkt.len() >= 2,
        "expected >= 2 market_1m pulses",
    )?;

    let sol1 = mkt[0]
        .symbols
        .iter()
        .find(|s| s.symbol == "SOLUSDT")
        .ok_or("missing SOLUSDT pulse 1")?;
    let sol2 = mkt[1]
        .symbols
        .iter()
        .find(|s| s.symbol == "SOLUSDT")
        .ok_or("missing SOLUSDT pulse 2")?;
    check(
        sol1.ticks_1m == 3
            && sol1.min_bid_l5_e8 == Some(2_500 * E8_128)
            && sol1.min_ask_l5_e8 == Some(4_200 * E8_128),
        &format!("Minute 1 SOLUSDT min L5 mismatch: {sol1:?}"),
    )?;
    check(
        sol2.ticks_1m == 0 && sol2.min_bid_l5_e8.is_none() && sol2.min_ask_l5_e8.is_none(),
        &format!("Minute 2 SOLUSDT honest null L5 mismatch: {sol2:?}"),
    )?;

    let raw_sol2 = raw_mkt[1]["symbols"]
        .as_array()
        .and_then(|arr| arr.iter().find(|s| s["symbol"].as_str() == Some("SOLUSDT")))
        .ok_or("missing raw SOLUSDT p2")?;
    check(
        raw_sol2["min_bid_l5_e8"].is_null() && raw_sol2["min_ask_l5_e8"].is_null(),
        &format!("raw JSON minute 2 L5 must be explicit null: {raw_sol2}"),
    )?;

    // Non-tagged Market1mSymbol handles full 128-bit i128::MAX / i64::MAX*4 without serde ContentVisitor f64 fallback,
    // while internally-tagged LiveEvent::BookL2 (serde_json without arbitrary_precision) handles up to u64::MAX (> i64::MAX) above.
    let huge_m1m_json = r#"{"symbol":"SOLUSDT","mid_e8":10000000000,"open_mid_e8":10000000000,"high_mid_e8":10000000000,"low_mid_e8":10000000000,"close_mid_e8":10000000000,"min_l1_depth_e8":100000000,"spread_bps":1.0,"spread_max_1m_bps":1.0,"spread_bin_bps":1.0,"sigma_60s_bps":10.0,"ticks_1m":1,"min_bid_l5_e8":170141183460469231731687303715884105727,"min_ask_l5_e8":36893488147419103228}"#;
    let m1m_huge: vortex_alfa::application::ablation_market_1m::Market1mSymbol =
        serde_json::from_str(huge_m1m_json)?;
    check(
        m1m_huge.min_bid_l5_e8 == Some(i128::MAX)
            && m1m_huge.min_ask_l5_e8 == Some(i128::from(i64::MAX) * 4),
        &format!("Market1mSymbol i128::MAX / i64::MAX*4 deserialization mismatch: {m1m_huge:?}"),
    )?;
    Ok(())
}

#[test]
fn test_bv03_entry_micro_snap_and_bv05_queue_realism_populated() -> TestResult {
    let dir = TempDirGuard::new("v43_bv03_bv05")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        25.0,
        60,
        vec![&M4_POLICY],
        &[CapitalTier::tier1000()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs(&mut run)?;

    let px = 100 * E8;
    let tick = 100_000;
    let ts = seed_sigma_step(&mut run, 10 * SEC, "SOLUSDT", px, tick, 10)?;

    // Active FundingTick with mark != index (basis = +20 bps)
    run.process_event(&ev_funding(
        ts + SEC,
        "SOLUSDT",
        0.0001,
        100 * E8 + 20_000_000,
        100 * E8,
        false,
    ))?;

    let (bq0, bq1, obump) = (500 * E8, 500 * E8, (px / 250).max(tick));
    let t = ts + 4 * SEC;

    // Trigger entry signal -> Place(Entry) queued with 25ms RTT
    run.process_event(&ev_obbo(
        t + 5 * MS,
        "SOLUSDT",
        px + obump,
        px + obump + tick,
    ))?;
    run.process_event(&ev_otrade(
        t + 10 * MS,
        "SOLUSDT",
        Side::Long,
        px + obump,
        500 * E8,
    ))?;
    run.process_event(&ev_trade(
        t + 15 * MS,
        "SOLUSDT",
        Side::Long,
        px + tick,
        5 * E8,
    ))?;
    run.process_event(&ev_book(t + 20 * MS, "SOLUSDT", px, px + tick, bq1, E8))?;

    // Release resting entry order into queue at t + 50ms (>= t + 20ms + 25ms RTT)
    run.process_event(&ev_book(t + 50 * MS, "SOLUSDT", px, px + tick, bq1, E8))?;

    // Partial maker entry fill #1 after 30ms queue wait (>= 20ms)
    run.process_event(&ev_trade(
        t + 80 * MS,
        "SOLUSDT",
        Side::Short,
        px,
        bq1 + 100_000_000,
    ))?;
    // Partial maker entry fill #2
    run.process_event(&ev_trade(t + 90 * MS, "SOLUSDT", Side::Short, px, 500 * E8))?;
    // Restore BBO & let TP release from 25ms RTT queue
    run.process_event(&ev_obbo(t + 140 * MS, "SOLUSDT", px, px + tick))?;
    run.process_event(&ev_book(t + 140 * MS, "SOLUSDT", px, px + tick, bq0, bq0))?;

    let tp_px = px + (px * 16) / 10_000;
    close_long_tp(&mut run, t + 2 * SEC, "SOLUSDT", tp_px, tick)?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "BV03/BV05 drift != 0")?;

    let raw_trades = read_jsonl_values(&dir.0.join("M4_Ref").join("trades.jsonl"))?;
    check(
        raw_trades.len() == 1,
        &format!("expected 1 trade, got {}", raw_trades.len()),
    )?;
    let obj = raw_trades[0].as_object().ok_or("trade JSON object")?;

    for key in [
        "entry_bid_l1_e8",
        "entry_ask_l1_e8",
        "entry_basis_bps",
        "entry_ofi_10s",
        "entry_hawkes_rho",
        "entry_spread_bps",
        "queue_wait_ms",
        "partial_fills",
        "l1_ratio_at_fill",
    ] {
        check(
            obj.contains_key(key),
            &format!("missing key {key} in trades.jsonl"),
        )?;
    }

    let bid_l1 = obj["entry_bid_l1_e8"].as_i64().ok_or("entry_bid_l1_e8")?;
    let ask_l1 = obj["entry_ask_l1_e8"].as_i64().ok_or("entry_ask_l1_e8")?;
    let basis = obj["entry_basis_bps"].as_f64().ok_or("entry_basis_bps")?;
    let ofi = obj["entry_ofi_10s"].as_f64().ok_or("entry_ofi_10s")?;
    let hawkes = obj["entry_hawkes_rho"].as_f64().ok_or("entry_hawkes_rho")?;
    let spread = obj["entry_spread_bps"].as_f64().ok_or("entry_spread_bps")?;
    let q_wait = obj["queue_wait_ms"].as_u64().ok_or("queue_wait_ms")?;
    let p_fills = obj["partial_fills"].as_u64().ok_or("partial_fills")?;
    let l1_ratio = obj["l1_ratio_at_fill"].as_f64().ok_or("l1_ratio_at_fill")?;

    check(
        bid_l1 == 50_000 * E8
            && ask_l1 == 100 * E8 + tick
            && (basis - 20.0).abs() < 0.1
            && ofi > 0.0
            && hawkes > 0.0
            && spread > 0.0
            && q_wait >= 20
            && p_fills == 2
            && (l1_ratio - 0.002).abs() < 1e-4,
        &format!("BV03/BV05 values mismatch: {obj:?}"),
    )?;
    Ok(())
}

#[test]
fn test_eng01_and_bv04_flight_recorder_per_tier_dedup_trade_id_fast_dd_500bp_zero_future(
) -> TestResult {
    // Part A (unit): snapshot_samples_at causality & per-tier dedup
    let mut fr = FlightRecorder::new();
    fr.on_book_l2(
        0,
        100 * SEC,
        (100 * E8, E8),
        (100 * E8 + 10_000, E8),
        10.0,
        0.2,
    );
    fr.on_book_l2(
        0,
        101 * SEC,
        (100 * E8, E8),
        (100 * E8 + 10_000, E8),
        10.0,
        0.4,
    );
    fr.on_book_l2(
        0,
        105 * SEC,
        (100 * E8, E8),
        (100 * E8 + 10_000, E8),
        10.0,
        0.9,
    );

    let snap = fr.snapshot_samples_at(0, 101 * SEC);
    check(
        snap.len() == 2
            && snap.iter().all(|s| s.sec_epoch <= 101)
            && snap[0].sec_epoch == 100
            && snap[1].sec_epoch == 101,
        &format!("snapshot_samples_at leaked future sample: {snap:?}"),
    )?;

    let t0 = 500 * SEC;
    check(
        fr.should_emit_tier(
            0,
            CapitalTier::tier100(),
            0,
            Side::Long,
            FlightTrigger::FastDd500bp,
            t0,
        ) && fr.should_emit_tier(
            0,
            CapitalTier::tier200(),
            0,
            Side::Long,
            FlightTrigger::FastDd500bp,
            t0 + 10 * SEC,
        ) && !fr.should_emit_tier(
            0,
            CapitalTier::tier100(),
            0,
            Side::Long,
            FlightTrigger::FastDd500bp,
            t0 + 299 * SEC,
        ) && fr.should_emit_tier(
            0,
            CapitalTier::tier100(),
            0,
            Side::Long,
            FlightTrigger::FastDd500bp,
            t0 + 300 * SEC,
        ),
        "FlightRecorder per-tier dedup mismatch",
    )?;

    // Part B (E2E): M1_V1_POLICY with [Tier100, Tier200] -> fast_dd_500bp + near_liq_10pct + isolated_liquidation
    let dir_b = TempDirGuard::new("v43_flight_fastdd")?;
    let mut run_b = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M1_V1_POLICY],
        &[CapitalTier::tier100(), CapitalTier::tier200()],
    );
    run_b.enable_vaults(&dir_b.0)?;
    seed_24_specs(&mut run_b)?;

    let px = 100 * E8;
    let tick = 10_000;
    let (_, t_entry) = open_long(&mut run_b, 10 * SEC, "ZETAUSDT", px, tick, 5_000 * E8)?;

    let step_dd = |r: &mut AblationRunner, t_ev: i64, drop_px: i64| -> TestResult {
        r.process_event(&ev_trade(
            t_ev - 200 * MS,
            "ZETAUSDT",
            Side::Short,
            drop_px,
            2 * E8,
        ))?;
        r.process_event(&ev_book(
            t_ev,
            "ZETAUSDT",
            drop_px,
            drop_px + tick,
            5 * E8,
            5 * E8,
        ))?;
        Ok(())
    };
    step_dd(&mut run_b, t_entry + 50 * SEC, 94 * E8 + 50_000_000)?; // -550 bps <= 600s
    step_dd(&mut run_b, t_entry + 90 * SEC, 90 * E8)?; // -1000 bps
    step_dd(&mut run_b, t_entry + 120 * SEC, 80 * E8)?; // -2000 bps -> liq

    let sum_b = run_b.finish(0)?;
    check(sum_b.global_max_abs_drift_e8 == 0, "Part B drift != 0")?;

    let trades_b: Vec<VaultTradeRecord> =
        read_jsonl(&dir_b.0.join("M1_CycleV1").join("trades.jsonl"))?;
    let evs_b: Vec<VaultEventRecord> =
        read_jsonl(&dir_b.0.join("M1_CycleV1").join("events.jsonl"))?;

    let bbs: Vec<&FlightBlackboxRecord> = evs_b
        .iter()
        .filter_map(|e| match e {
            VaultEventRecord::FlightBlackbox60s(rec) => Some(rec),
            _ => None,
        })
        .collect();
    check(
        bbs.len() == 6,
        &format!("expected 6 flight_blackbox_60s events, got {}", bbs.len()),
    )?;

    for tier in [CapitalTier::tier100(), CapitalTier::tier200()] {
        for trig in [
            FlightTrigger::FastDd500bp,
            FlightTrigger::NearLiq10pct,
            FlightTrigger::IsolatedLiquidation,
        ] {
            check(
                bbs.iter().any(|b| b.tier == tier && b.trigger == trig),
                &format!("missing trigger {trig:?} for {tier:?}"),
            )?;
        }
    }

    for rec in &bbs {
        let max_sec = rec.ts_ns / SEC;
        check(
            rec.trade_id > 0
                && !rec.samples.is_empty()
                && rec.samples.iter().all(|s| s.sec_epoch <= max_sec)
                && rec.samples.iter().any(|s| s.hawkes_rho > 0.0),
            &format!("blackbox invariants failed: {rec:?}"),
        )?;
    }

    for tier in [CapitalTier::tier100(), CapitalTier::tier200()] {
        let tr_tid = trades_b
            .iter()
            .find(|t| t.tier == tier && t.exit_reason == ExitReason::IsolatedLiquidation)
            .map(|t| t.trade_id)
            .ok_or("missing liquidated trade")?;
        let liq_tid = evs_b
            .iter()
            .find_map(|e| match e {
                VaultEventRecord::Liquidation {
                    tier: t, trade_id, ..
                } if *t == tier => Some(*trade_id),
                _ => None,
            })
            .ok_or("missing Liquidation event")?;
        let bb_tid = bbs
            .iter()
            .find(|b| b.tier == tier && b.trigger == FlightTrigger::IsolatedLiquidation)
            .map(|b| b.trade_id)
            .ok_or("missing isolated_liquidation blackbox")?;
        check(
            bb_tid == tr_tid && tr_tid == liq_tid && tr_tid > 0,
            &format!("trade_id mismatch for {tier:?}: bb={bb_tid} tr={tr_tid} liq={liq_tid}"),
        )?;
    }

    // Part C (E2E negative): wait 605s before crossing -550 bps -> fast_dd_500bp must NOT fire
    let dir_c = TempDirGuard::new("v43_flight_slowdd")?;
    let mut run_c = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M1_V1_POLICY],
        &[CapitalTier::tier100()],
    );
    run_c.enable_vaults(&dir_c.0)?;
    seed_24_specs(&mut run_c)?;
    let (_, t_c) = open_long(&mut run_c, 10 * SEC, "ZETAUSDT", px, tick, 5_000 * E8)?;
    run_c.process_event(&ev_book(
        t_c + 605 * SEC,
        "ZETAUSDT",
        94 * E8 + 50_000_000,
        94 * E8 + 50_000_000 + tick,
        5 * E8,
        5 * E8,
    ))?;
    run_c.finish(0)?;

    let trades_c: Vec<VaultTradeRecord> =
        read_jsonl(&dir_c.0.join("M1_CycleV1").join("trades.jsonl"))?;
    let evs_c: Vec<VaultEventRecord> =
        read_jsonl(&dir_c.0.join("M1_CycleV1").join("events.jsonl"))?;
    check(
        trades_c.len() == 1 && trades_c[0].sec_to_mae_500_bp.is_some_and(|s| s > 600),
        &format!("expected sec_to_mae_500_bp > 600, got {:?}", trades_c),
    )?;
    check(
        !evs_c.iter().any(|e| {
            matches!(
                e,
                VaultEventRecord::FlightBlackbox60s(r) if r.trigger == FlightTrigger::FastDd500bp
            )
        }),
        "fast_dd_500bp must NOT fire when sec_to_mae_500_bp > 600",
    )?;
    Ok(())
}

#[test]
fn test_bv06_engine_rss_kib_zero_panic_cross_platform() -> TestResult {
    check(
        parse_statm_resident_kib(b"12345 2500 1000 1 0 500 0\n") == 10_000,
        "valid statm payload parse failed",
    )?;
    check(
        parse_statm_resident_kib(b"  12345   2500\t1000\r\n") == 10_000
            && parse_statm_resident_kib(b"100 42") == 168,
        "whitespace statm edge case parse failed",
    )?;
    for bad in [
        &b""[..],
        b"   \t\n",
        b"12345",
        b"12345 ",
        b"12345 abc",
        b"12345 250abc",
        b"12345 -10",
        b"1 18446744073709551616",
        b"1 99999999999999999999999",
    ] {
        check(
            parse_statm_resident_kib(bad) == 0,
            &format!("malformed/overflow statm must return 0: {bad:?}"),
        )?;
    }

    let _rss_now: u64 = read_engine_rss_kib();

    let dir = TempDirGuard::new("v43_bv06_rss")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M4_POLICY],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    run.process_event(&LiveEvent::FeederStatus {
        recv_ns: 10 * SEC,
        exch_ns: 10 * SEC,
        status: "RSS_15M".into(),
        detail: "rss".into(),
        feeder_rss_kib: 54321,
    })?;
    run.finish(0)?;

    let raw_evs = read_jsonl_values(&dir.0.join("M4_Ref").join("events.jsonl"))?;
    let fs_ev = raw_evs
        .iter()
        .find(|v| {
            v["event_type"].as_str() == Some("feeder_status")
                && v["status"].as_str() == Some("RSS_15M")
        })
        .ok_or("missing RSS_15M feeder_status")?;
    check(
        fs_ev
            .get("engine_rss_kib")
            .and_then(|v| v.as_u64())
            .is_some()
            && fs_ev["feeder_rss_kib"].as_u64() == Some(54321),
        &format!("feeder_status RSS mismatch: {fs_ev}"),
    )?;
    Ok(())
}

#[test]
fn test_bc01_vetoes_caused_while_open_slot_cap_and_side_cap_attribution() -> TestResult {
    let dir = TempDirGuard::new("v43_bc01_vetoes")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M4_POLICY],
        &[CapitalTier::tier2000()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs(&mut run)?;

    let px = 100 * E8;
    let tick = 100_000;
    let mut t = 10 * SEC;

    // Open 1 Short (DOGEUSDT) first so directional imbalance stays <= 3 while opening 5 Longs
    let (te_doge, _) = open_short(&mut run, t, "DOGEUSDT", px, tick, 5_000 * E8)?;
    t = te_doge + 6 * SEC;

    let longs = ["SOLUSDT", "SUIUSDT", "AVAXUSDT", "LINKUSDT", "NEARUSDT"];
    for sym in longs {
        let (te, _) = open_long(&mut run, t, sym, px, tick, 5_000 * E8)?;
        t = te + 6 * SEC;
    }

    // Now nl = 5, ns = 1, total = 6 < 10 -> Long signal on XRPUSDT triggers side_cap veto once
    t = fire_single_signal_veto(&mut run, t, "XRPUSDT", Side::Long, px, tick)?;
    t += 6 * SEC;

    // Open 4 more Shorts (total = 10 == MAX_TOTAL_SLOTS)
    let late_shorts = ["ADAUSDT", "UNIUSDT", "DOTUSDT", "PENDLEUSDT"];
    for sym in late_shorts {
        let (te, _) = open_short(&mut run, t, sym, px, tick, 5_000 * E8)?;
        t = te + 6 * SEC;
    }

    // Fire Short signal on XLMUSDT -> slot_cap veto once
    t = fire_single_signal_veto(&mut run, t, "XLMUSDT", Side::Short, px, tick)?;

    // Close 1 Long (SOLUSDT) via TakeProfitSv, let remaining (including late Shorts) close at EOF
    let tp_long = px + (px * 16) / 10_000;
    close_long_tp(&mut run, t + 5 * SEC, "SOLUSDT", tp_long, tick)?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "BC01 drift != 0")?;

    let trades: Vec<VaultTradeRecord> = read_jsonl(&dir.0.join("M4_Ref").join("trades.jsonl"))?;
    check(
        trades.len() == 10,
        &format!("expected 10 trades in M4_Ref, got {}", trades.len()),
    )?;

    let find_tr = |sym: &str| {
        trades
            .iter()
            .find(|tr| tr.symbol == sym)
            .ok_or_else(|| format!("missing trade for {sym}"))
    };

    let doge = find_tr("DOGEUSDT")?;
    check(
        doge.vetoes_caused_while_open == 1,
        &format!(
            "DOGEUSDT (Short open during both) expected 1 veto, got {}",
            doge.vetoes_caused_while_open
        ),
    )?;
    for sym in longs {
        let tr = find_tr(sym)?;
        check(
            tr.vetoes_caused_while_open == 2,
            &format!(
                "{sym} (Long open during both) expected 2 vetoes, got {}",
                tr.vetoes_caused_while_open
            ),
        )?;
    }
    for sym in late_shorts {
        let tr = find_tr(sym)?;
        check(
            tr.vetoes_caused_while_open == 1 && tr.exit_reason == ExitReason::EndOfStreamMtm,
            &format!("{sym} (late Short EOF) expected 1 veto, got {tr:?}"),
        )?;
    }
    check(
        find_tr("SOLUSDT")?.exit_reason == ExitReason::TakeProfitSv,
        "SOLUSDT should close via TakeProfitSv",
    )?;
    Ok(())
}

#[test]
fn test_bc04_age_at_max_mae_and_best_upnl_after_200bp_strictly_causal() -> TestResult {
    // Unit verification matching Trade B path
    let mut traj = TradeTrajectory5::new();
    let ets = 100 * SEC;
    let epx = 100 * E8;
    traj.on_ladder_tick(ets + 5 * SEC, ets, Side::Long, epx, 100 * E8 + 30_000_000); // +30 bps
    traj.on_ladder_tick(ets + 10 * SEC, ets, Side::Long, epx, 98 * E8 + 50_000_000); // -150 bps
    traj.on_ladder_tick(ets + 25 * SEC, ets, Side::Long, epx, 96 * E8 + 80_000_000); // -320 bps
    traj.on_ladder_tick(ets + 40 * SEC, ets, Side::Long, epx, 99 * E8 + 60_000_000); // -40 bps
    traj.on_ladder_tick(ets + 50 * SEC, ets, Side::Long, epx, 97 * E8 + 50_000_000); // -250 bps
    traj.on_ladder_tick(ets + 55 * SEC, ets, Side::Long, epx, 99 * E8 + 90_000_000); // -10 bps
    check(
        traj.age_at_max_mae_s() == Some(25) && traj.best_upnl_after_200bp_bps() == Some(-10),
        &format!("unit BC04 mismatch: {traj:?}"),
    )?;

    // E2E verification through AblationRunner -> trades.jsonl
    let dir = TempDirGuard::new("v43_bc04_causal")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M4_POLICY],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs(&mut run)?;

    let px = 100 * E8;
    let tick = 100_000;

    // Trade A (ADAUSDT): closes green without ever dropping negative
    let (ta_end, _) = open_long(&mut run, 10 * SEC, "ADAUSDT", px, tick, 5_000 * E8)?;
    let tp_a = px + (px * 16) / 10_000;
    let tb_start = close_long_tp(&mut run, ta_end + 2 * SEC, "ADAUSDT", tp_a, tick)?;

    // Trade B (SOLUSDT): +30bp@5s -> -150bp@10s -> -320bp@25s -> -40bp@40s -> -250bp@50s -> -10bp@55s -> EOF
    let (_, tb_fill) = open_long(
        &mut run,
        tb_start + 5 * SEC,
        "SOLUSDT",
        px,
        tick,
        5_000 * E8,
    )?;
    for (dt_s, bid_px) in [
        (5_i64, 100 * E8 + 30_000_000),
        (10_i64, 98 * E8 + 50_000_000),
        (25_i64, 96 * E8 + 80_000_000),
        (40_i64, 99 * E8 + 60_000_000),
        (50_i64, 97 * E8 + 50_000_000),
        (55_i64, 99 * E8 + 90_000_000),
    ] {
        run.process_event(&ev_book(
            tb_fill + dt_s * SEC,
            "SOLUSDT",
            bid_px,
            bid_px + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "BC04 drift != 0")?;

    let raw_trades = read_jsonl_values(&dir.0.join("M4_Ref").join("trades.jsonl"))?;
    let trades: Vec<VaultTradeRecord> = read_jsonl(&dir.0.join("M4_Ref").join("trades.jsonl"))?;
    check(
        trades.len() == 2 && raw_trades.len() == 2,
        "expected 2 trades in BC04",
    )?;

    let raw_a = raw_trades
        .iter()
        .find(|v| v["symbol"].as_str() == Some("ADAUSDT"))
        .ok_or("missing raw ADAUSDT")?;
    check(
        raw_a["age_at_max_mae_s"].is_null() && raw_a["best_upnl_after_200bp_bps"].is_null(),
        &format!("Trade A green trade must have explicit null BC04 keys: {raw_a}"),
    )?;

    let tr_b = trades
        .iter()
        .find(|t| t.symbol == "SOLUSDT")
        .ok_or("missing SOLUSDT Trade B")?;
    check(
        tr_b.age_at_max_mae_s == Some(25) && tr_b.best_upnl_after_200bp_bps == Some(-10),
        &format!("Trade B BC04 mismatch: {tr_b:?}"),
    )?;
    Ok(())
}

#[test]
fn test_bg02_exit_micro_snap_and_bg03_tp_ceiling_diag() -> TestResult {
    let dir = TempDirGuard::new("v43_bg02_bg03")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M4_POLICY],
        &[CapitalTier::tier1000()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs(&mut run)?;

    let px = 100 * E8;
    let tick = 100_000;

    // Trade 1 (SOLUSDT): high vol (sigma >= 30 bps) -> tp_target=16.0, clamped=1, funding shift overshoot > 0
    let (t1_end, _) = open_side(
        &mut run,
        (10 * SEC, "SOLUSDT", Side::Long),
        (px, tick, 5_000 * E8, 12),
    )?;
    run.process_event(&ev_funding(t1_end + SEC, "SOLUSDT", 0.0005, px, px, true))?;
    // Seed active OracleBbo & BookL2 depth delta right before exit so ExitMicroSnap fields are populated
    run.process_event(&ev_obbo(
        t1_end + 2 * SEC,
        "SOLUSDT",
        px + 500_000,
        px + 500_000 + tick,
    ))?;
    let tp1_shifted = px + (px * 21) / 10_000;
    run.process_event(&ev_book(
        t1_end + 2 * SEC + 100 * MS,
        "SOLUSDT",
        tp1_shifted - 2 * tick,
        tp1_shifted + 2 * tick,
        2_000 * E8,
        500 * E8,
    ))?;
    run.process_event(&ev_trade(
        t1_end + 3 * SEC,
        "SOLUSDT",
        Side::Long,
        tp1_shifted + 5 * tick,
        10_000 * E8,
    ))?;

    // Trade 2 (ADAUSDT): moderate vol (sigma ~ 22 bps, so 0.60 * sigma ~ 13.4 bps < 16.0 -> clamped=0)
    let (t2_end, _) = open_side(
        &mut run,
        (t1_end + 10 * SEC, "ADAUSDT", Side::Long),
        (px, tick, 5_000 * E8, 5),
    )?;
    run.process_event(&ev_obbo(
        t2_end + SEC,
        "ADAUSDT",
        px + 300_000,
        px + 300_000 + tick,
    ))?;
    let tp2_upper = px + (px * 16) / 10_000;
    let t3_start = close_long_tp(&mut run, t2_end + 2 * SEC, "ADAUSDT", tp2_upper, tick)?;

    // Trade 3 (AVAXUSDT): EOF close -> exit_overshoot_bps == 0.0 and ExitMicroSnap populated
    let (t3_end, _) = open_side(
        &mut run,
        (t3_start + 10 * SEC, "AVAXUSDT", Side::Long),
        (px, tick, 5_000 * E8, 10),
    )?;
    run.process_event(&ev_obbo(
        t3_end + SEC,
        "AVAXUSDT",
        px + 400_000,
        px + 400_000 + tick,
    ))?;
    run.process_event(&ev_book(
        t3_end + 2 * SEC,
        "AVAXUSDT",
        px,
        px + tick,
        3_000 * E8,
        1_000 * E8,
    ))?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "BG02/BG03 drift != 0")?;

    let trades: Vec<VaultTradeRecord> = read_jsonl(&dir.0.join("M4_Ref").join("trades.jsonl"))?;
    let raw_trades = read_jsonl_values(&dir.0.join("M4_Ref").join("trades.jsonl"))?;
    check(
        trades.len() == 3 && raw_trades.len() == 3,
        "expected 3 trades in BG02/BG03",
    )?;

    for raw in &raw_trades {
        let obj = raw.as_object().ok_or("trade JSON object")?;
        for k in [
            "exit_sigma_60s_bps",
            "exit_spread_byb_bps",
            "exit_ofi_10s",
            "exit_u_bin_bps",
            "tp_target_bps",
            "exit_overshoot_bps",
            "tp_clamped_16",
        ] {
            check(obj.contains_key(k), &format!("missing key {k} in {obj:?}"))?;
        }
    }

    let tr1 = trades
        .iter()
        .find(|t| t.symbol == "SOLUSDT")
        .ok_or("missing SOLUSDT")?;
    let actual_gross_1 =
        ((tr1.exit_px_e8 as f64 - tr1.entry_px_e8 as f64) / tr1.entry_px_e8 as f64) * 10_000.0;
    check(
        tr1.exit_reason == ExitReason::TakeProfitSv
            && (tr1.tp_diag.tp_target_bps - 16.0).abs() < 1e-4
            && tr1.tp_diag.tp_clamped_16 == 1
            && tr1.tp_diag.exit_overshoot_bps > 0.0
            && (f64::from(tr1.tp_diag.exit_overshoot_bps) - (actual_gross_1 - 16.0)).abs() < 1e-2
            && tr1.exit_snap.exit_sigma_60s_bps > 0.0
            && tr1.exit_snap.exit_spread_byb_bps > 0.0
            && tr1.exit_snap.exit_ofi_10s != 0.0
            && tr1.exit_snap.exit_u_bin_bps != 0.0,
        &format!("Trade 1 BG02/BG03 mismatch: actual_gross_1={actual_gross_1}, {tr1:?}"),
    )?;

    let tr2 = trades
        .iter()
        .find(|t| t.symbol == "ADAUSDT")
        .ok_or("missing ADAUSDT")?;
    check(
        tr2.exit_reason == ExitReason::TakeProfitSv
            && tr2.tp_diag.tp_clamped_16 == 0
            && tr2.tp_diag.tp_target_bps >= 10.0
            && tr2.tp_diag.tp_target_bps < 16.0,
        &format!("Trade 2 BG03 moderate vol mismatch: {tr2:?}"),
    )?;

    let tr3 = trades
        .iter()
        .find(|t| t.symbol == "AVAXUSDT")
        .ok_or("missing AVAXUSDT")?;
    check(
        tr3.exit_reason == ExitReason::EndOfStreamMtm
            && tr3.tp_diag.exit_overshoot_bps == 0.0
            && tr3.exit_snap.exit_sigma_60s_bps > 0.0
            && tr3.exit_snap.exit_spread_byb_bps > 0.0
            && tr3.exit_snap.exit_ofi_10s != 0.0
            && tr3.exit_snap.exit_u_bin_bps != 0.0,
        &format!("Trade 3 EOF BG02/BG03 mismatch: {tr3:?}"),
    )?;
    Ok(())
}

#[test]
fn test_bg01_post_tp_first_hit_60s_only_m4f3_tier100_plus20_minus10_timeout_under_no_post_close(
) -> TestResult {
    let dir = TempDirGuard::new("v43_bg01")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![
            &M1_FORTRESS_V3_POLICY,
            &M4_V1_POLICY,
            &M4_FORTRESS_V3_POLICY,
        ],
        &[CapitalTier::tier100(), CapitalTier::tier200()],
    );
    run.enable_vaults_with_options(&dir.0, false)?;
    check(
        !run.has_post_close_telemetry(),
        "post_close_telemetry must be false",
    )?;
    seed_24_specs(&mut run)?;

    let px = 100 * E8;
    let tick = 100_000;
    let tp_px = px + (px * 16) / 10_000; // 10_016_000_000 exact for 100*E8 + 16 bps

    let mid_for_bps =
        |bps: f64| -> i64 { ((tp_px as f64) * (1.0 + bps / 10_000.0)).round() as i64 };
    let send_mid =
        |r: &mut AblationRunner, t_ev: i64, sym: &str, tk: i64, bps: f64| -> TestResult {
            let m = mid_for_bps(bps);
            r.process_event(&ev_book(t_ev, sym, m - tk, m + tk, 1_000 * E8, 1_000 * E8))?;
            Ok(())
        };

    // Also close 1 TakeProfitSv on ZETAUSDT (M1_FortressV3 only) to prove M1_FortressV3 emits 0 BG01 events
    let (tz_end, _) = open_long(&mut run, 10 * SEC, "ZETAUSDT", px, 10_000, 5_000 * E8)?;
    let tz_close = close_long_tp(&mut run, tz_end + 2 * SEC, "ZETAUSDT", tp_px, 10_000)?;
    send_mid(&mut run, tz_close + 61 * SEC, "ZETAUSDT", 10_000, 25.0)?;

    // 1. SOLUSDT: +5bp@5s, +22bp@12s (Plus20 @ 12000ms), +10bp@15s, -15bp@30s, +8bp@60s
    let (t1_end, _) = open_long(
        &mut run,
        tz_close + 70 * SEC,
        "SOLUSDT",
        px,
        tick,
        5_000 * E8,
    )?;
    let t1_close = close_long_tp(&mut run, t1_end + 2 * SEC, "SOLUSDT", tp_px, tick)?;
    for (dt_s, bps) in [(5, 5.0), (12, 22.0), (15, 10.0), (30, -15.0), (60, 8.0)] {
        send_mid(&mut run, t1_close + dt_s * SEC, "SOLUSDT", tick, bps)?;
    }

    // 2. ADAUSDT: -12bp@8s (Minus10 @ 8000ms), +25bp@25s, +5bp@60s
    let (t2_end, _) = open_long(
        &mut run,
        t1_close + 70 * SEC,
        "ADAUSDT",
        px,
        tick,
        5_000 * E8,
    )?;
    let t2_close = close_long_tp(&mut run, t2_end + 2 * SEC, "ADAUSDT", tp_px, tick)?;
    for (dt_s, bps) in [(8, -12.0), (25, 25.0), (60, 5.0)] {
        send_mid(&mut run, t2_close + dt_s * SEC, "ADAUSDT", tick, bps)?;
    }

    // 3. AVAXUSDT: +5bp@5s, -4bp@15s, +12bp@35s, +2bp@60s (Timeout @ 60000ms)
    let (t3_end, _) = open_long(
        &mut run,
        t2_close + 70 * SEC,
        "AVAXUSDT",
        px,
        tick,
        5_000 * E8,
    )?;
    let t3_close = close_long_tp(&mut run, t3_end + 2 * SEC, "AVAXUSDT", tp_px, tick)?;
    for (dt_s, bps) in [(5, 5.0), (15, -4.0), (35, 12.0), (60, 2.0)] {
        send_mid(&mut run, t3_close + dt_s * SEC, "AVAXUSDT", tick, bps)?;
    }

    // 4. LINKUSDT: +5bp@10s then EOF drain (eof_truncated: true)
    let (t4_end, _) = open_long(
        &mut run,
        t3_close + 70 * SEC,
        "LINKUSDT",
        px,
        tick,
        5_000 * E8,
    )?;
    let t4_close = close_long_tp(&mut run, t4_end + 2 * SEC, "LINKUSDT", tp_px, tick)?;
    send_mid(&mut run, t4_close + 10 * SEC, "LINKUSDT", tick, 5.0)?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "BG01 drift != 0")?;

    for arm in [ArmId::M1FortressV3, ArmId::M4CycleV1, ArmId::M4FortressV3] {
        let path = dir
            .0
            .join(policy_for(arm).vault_dir_name())
            .join("events.jsonl");
        let raw_evs = read_jsonl_values(&path)?;
        let pc_cnt = raw_evs
            .iter()
            .filter(|v| v["event_type"].as_str() == Some("post_close_update"))
            .count();
        check(
            pc_cnt == 0,
            &format!("{arm:?} emitted {pc_cnt} post_close_update under no-post-close mode"),
        )?;
        let bg_cnt = raw_evs
            .iter()
            .filter(|v| v["event_type"].as_str() == Some("post_tp_first_hit_60s"))
            .count();
        if arm != ArmId::M4FortressV3 {
            check(
                bg_cnt == 0,
                &format!("{arm:?} must emit 0 post_tp_first_hit_60s events, got {bg_cnt}"),
            )?;
        }
    }

    let m4f3_evs: Vec<VaultEventRecord> =
        read_jsonl(&dir.0.join("M4_FortressV3").join("events.jsonl"))?;
    let bg_recs: Vec<&PostTpFirstHit60sRecord> = m4f3_evs
        .iter()
        .filter_map(|e| match e {
            VaultEventRecord::PostTpFirstHit60s(r) => Some(r),
            _ => None,
        })
        .collect();

    check(
        bg_recs.len() == 4
            && bg_recs.iter().all(|r| r.tier == CapitalTier::tier100())
            && !bg_recs.iter().any(|r| r.tier == CapitalTier::tier200()),
        &format!("expected exactly 4 Tier100 BG01 events in M4_FortressV3, got {bg_recs:?}"),
    )?;

    let find_bg = |sym: &str| {
        bg_recs
            .iter()
            .find(|r| r.symbol == sym)
            .copied()
            .ok_or_else(|| format!("missing BG01 record for {sym}"))
    };

    let sol = find_bg("SOLUSDT")?;
    check(
        sol.first_hit_10_20 == FirstHit1020::Plus20
            && sol.first_hit_ms == 12_000
            && sol.mo_5s_bps.is_some_and(|v| (v - 5.0).abs() < 0.2)
            && sol.mo_15s_bps.is_some_and(|v| (v - 10.0).abs() < 0.2)
            && sol.mo_60s_bps.is_some_and(|v| (v - 8.0).abs() < 0.2)
            && sol.post_mfe_60s_bps >= 22.0 - 0.2
            && sol.post_mae_60s_bps <= -15.0 + 0.2
            && !sol.eof_truncated,
        &format!("SOLUSDT BG01 mismatch: {sol:?}"),
    )?;

    let ada = find_bg("ADAUSDT")?;
    check(
        ada.first_hit_10_20 == FirstHit1020::Minus10
            && ada.first_hit_ms == 8_000
            && !ada.eof_truncated,
        &format!("ADAUSDT BG01 mismatch: {ada:?}"),
    )?;

    let avax = find_bg("AVAXUSDT")?;
    check(
        avax.first_hit_10_20 == FirstHit1020::Timeout
            && avax.first_hit_ms == 60_000
            && !avax.eof_truncated,
        &format!("AVAXUSDT BG01 mismatch: {avax:?}"),
    )?;

    let link = find_bg("LINKUSDT")?;
    check(
        link.first_hit_10_20 == FirstHit1020::Timeout
            && link.first_hit_ms == 60_000
            && link.mo_5s_bps.is_some_and(|v| (v - 5.0).abs() < 0.2)
            && link.mo_15s_bps.is_none()
            && link.mo_60s_bps.is_none()
            && link.eof_truncated,
        &format!("LINKUSDT BG01 mismatch: {link:?}"),
    )?;
    Ok(())
}
