#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use serde::de::DeserializeOwned;
use serde_json::Value;
use vortex_alfa::application::ablation_cycle_counters::CycleExtremaState;
use vortex_alfa::application::ablation_fifo::FifoDualClockEngine;
use vortex_alfa::application::ablation_forensics::ForensicTracker;
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_market_1m_types::OpenSnap15mRecord;
use vortex_alfa::application::ablation_pruning::PruneRule;
use vortex_alfa::application::ablation_runner::{AblationRunner, ClosedTradeRecord, M_CUM_REF};
use vortex_alfa::application::ablation_telemetry_views::{build_open_positions, OpenPositionView};
use vortex_alfa::application::ablation_v43_sensors::{capture_entry_micro_snap, EntryMicroSnap};
use vortex_alfa::application::ablation_vault_types::{
    VaultEventRecord, VaultLatestState, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::policy_for;
use vortex_alfa::domain::arms::universes::{all_v43_tradeable_union, ORACLE_SYMBOL};
use vortex_alfa::domain::cycle_flush::{CycleFlushEvent, CycleFlushVariant, LOCKED_24H_NS};
use vortex_alfa::domain::fees::{leg_fee_e8, FeeSchedule};
use vortex_alfa::domain::signals::ablation_signals::{SignalEngine, SymbolMicroState};
use vortex_alfa::domain::signals::ablation_types::{
    ArmId, ArmMetricsSnapshot, CapitalTier, EntrySignal, ExitReason, InstrumentSpecE8, LiveEvent,
    VORTEX_ENGINE_VERSION,
};
use vortex_alfa::domain::types::{NotionalE8, Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;
const HOUR: i64 = 3_600 * SEC;

const _: () = assert!(size_of::<EntryMicroSnap>() == 56 && size_of::<EntryMicroSnap>() <= 64);
const _: () = assert!(size_of::<CycleExtremaState>() == 64 && size_of::<CycleExtremaState>() <= 64);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v431b_{tag}_{}_{seq}", std::process::id()));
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
    if !cond {
        return Err(msg.into());
    }
    Ok(())
}

fn write_cmd_atomic(dir: &Path, name: &str, body: &str) -> TestResult {
    fs::create_dir_all(dir)?;
    let tmp = dir.join(format!(".{name}.json.tmp"));
    let dst = dir.join(format!("{name}.json"));
    fs::write(&tmp, body.as_bytes())?;
    fs::rename(&tmp, &dst)?;
    Ok(())
}

fn read_json<T: DeserializeOwned>(path: &Path) -> Result<T, Box<dyn Error>> {
    Ok(serde_json::from_str(&fs::read_to_string(path)?)?)
}

fn read_jsonl<T: DeserializeOwned>(path: &Path) -> Result<Vec<T>, Box<dyn Error>> {
    if !path.is_file() {
        return Ok(Vec::new());
    }
    fs::read_to_string(path)?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| Ok(serde_json::from_str::<T>(l)?))
        .collect()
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

fn ev_book(t: i64, sym: &str, bid: i64, ask: i64, bq: i64, aq: i64) -> LiveEvent {
    ev_book_l5(
        t,
        sym,
        (bid, ask, bq, aq),
        (
            i128::from(bq).saturating_mul(5),
            i128::from(aq).saturating_mul(5),
        ),
    )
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
        next_funding_ns: t + 8 * HOUR,
        mark_price_e8: mark_px_e8,
        index_price_e8: index_px_e8,
        is_settlement,
        open_interest_e8: None,
    }
}

fn seed_24_specs_and_books(run: &mut AblationRunner, t0: i64) -> TestResult {
    run.process_event(&ev_spec(t0, ORACLE_SYMBOL, 100_000, 100_000))?;
    run.process_event(&ev_obbo(t0, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_otrade(
        t0 + MS,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;
    for (idx, sym) in all_v43_tradeable_union().into_iter().enumerate() {
        let dt = t0 + ((idx as i64) + 2) * MS;
        let tk = if sym == "1000PEPEUSDT" {
            10_000
        } else {
            100_000
        };
        run.process_event(&ev_spec(dt, sym, tk, 100_000))?;
        run.process_event(&ev_obbo(dt, sym, 100 * E8, 100 * E8 + tk))?;
        run.process_event(&ev_book(
            dt,
            sym,
            100 * E8,
            100 * E8 + tk,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }
    Ok(())
}

fn open_pos_l5(
    run: &mut AblationRunner,
    (t0, sym, side): (i64, &str, Side),
    (px, tick, fill_qty): (i64, i64, i64),
    l5: (i128, i128),
) -> Result<i64, Box<dyn Error>> {
    let (bq0, bq1, jump, obump) = (1_000 * E8, 5_000 * E8, px / 500, px / 250);
    let (ob_bid, ob_ask, otr_px, bq_book, aq_book, fill_tr_side, fill_px) = match side {
        Side::Long => (
            px + obump,
            px + obump + tick,
            px + obump,
            bq1,
            E8,
            Side::Short,
            px,
        ),
        Side::Short => (
            px - obump,
            px - obump + tick,
            px - obump,
            E8,
            bq1,
            Side::Long,
            px + tick,
        ),
    };
    let seq = [
        ev_obbo(t0, sym, px, px + tick),
        ev_book_l5(t0, sym, (px, px + tick, bq0, bq0), l5),
        ev_book_l5(t0 + SEC, sym, (px + jump, px + jump + tick, bq0, bq0), l5),
        ev_book_l5(t0 + 2 * SEC, sym, (px, px + tick, bq0, bq0), l5),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t0 + 5 * SEC + 5 * MS, sym, ob_bid, ob_ask),
        ev_otrade(t0 + 5 * SEC + 10 * MS, sym, side, otr_px, 500 * E8),
        ev_book_l5(
            t0 + 5 * SEC + 20 * MS,
            sym,
            (px, px + tick, bq_book, aq_book),
            l5,
        ),
        ev_trade(
            t0 + 5 * SEC + 30 * MS,
            sym,
            fill_tr_side,
            fill_px,
            bq1 + fill_qty,
        ),
        ev_obbo(t0 + 5 * SEC + 40 * MS, sym, px, px + tick),
        ev_book_l5(t0 + 5 * SEC + 50 * MS, sym, (px, px + tick, bq0, bq0), l5),
    ];
    for ev in &seq {
        run.process_event(ev)?;
    }
    Ok(t0 + 5 * SEC + 50 * MS)
}

fn open_pos_causal(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<i64, Box<dyn Error>> {
    open_pos_l5(
        run,
        (t0, sym, side),
        (px, tick, fill_qty),
        (5_000 * E8_128, 5_000 * E8_128),
    )
}

fn close_side_tp(
    run: &mut AblationRunner,
    t: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
) -> Result<i64, Box<dyn Error>> {
    let (tp_bid, tp_ask, tr_side, tr_px) = match side {
        Side::Long => {
            let tp = px + (px * 18) / 10_000;
            (tp - tick, tp + tick, Side::Long, tp + tick)
        }
        Side::Short => {
            let tp = px - (px * 18) / 10_000;
            (tp - tick, tp + tick, Side::Short, tp - tick)
        }
    };
    run.process_event(&ev_book(t, sym, tp_bid, tp_ask, 1_000 * E8, 1_000 * E8))?;
    run.process_event(&ev_obbo(t, sym, tp_bid, tp_ask))?;
    run.process_event(&ev_trade(t + 10 * MS, sym, tr_side, tr_px, 10_000 * E8))?;
    run.process_event(&ev_obbo(t + 20 * MS, sym, px, px + tick))?;
    run.process_event(&ev_book(
        t + 20 * MS,
        sym,
        px,
        px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    Ok(t + 20 * MS)
}

fn pulse_oracle(run: &mut AblationRunner, t: i64) -> Result<i64, Box<dyn Error>> {
    let tp = ((t / MIN) + 2) * MIN;
    run.process_event(&ev_obbo(tp, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    Ok(tp)
}

fn find_snap(
    st: &VaultLatestState,
    arm: ArmId,
    tier: CapitalTier,
) -> Result<&ArmMetricsSnapshot, Box<dyn Error>> {
    st.snapshots
        .iter()
        .find(|s| s.arm == arm && s.tier == tier)
        .ok_or_else(|| format!("missing latest_state snapshot {arm:?}@{tier:?}").into())
}

#[test]
fn test_1_bv03b_entry_micro_snap_symmetry_side_l5_and_layout() -> TestResult {
    check(
        size_of::<EntryMicroSnap>() == 56 && size_of::<EntryMicroSnap>() <= 64,
        &format!(
            "EntryMicroSnap size_of mismatch: {}",
            size_of::<EntryMicroSnap>()
        ),
    )?;

    // Unit-verify capture_entry_micro_snap on missing L5 & non-finite btc_u_bps
    let empty_st = SymbolMicroState::default();
    for bad_btc in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        for side in [Side::Long, Side::Short] {
            let snap_none = capture_entry_micro_snap(None, side, bad_btc, 10 * SEC);
            let snap_empty = capture_entry_micro_snap(Some(&empty_st), side, bad_btc, 10 * SEC);
            for snap in [snap_none, snap_empty] {
                check(
                    snap.entry_tfi_10s == 0.0
                        && snap.entry_er_5m == 0.0
                        && snap.entry_sigma_15m_bps == 0.0
                        && snap.entry_btc_u_bps == 0.0
                        && snap.entry_same_l5_usd == 0.0
                        && snap.entry_tfi_10s.is_finite()
                        && snap.entry_er_5m.is_finite()
                        && snap.entry_sigma_15m_bps.is_finite()
                        && snap.entry_btc_u_bps.is_finite()
                        && snap.entry_same_l5_usd.is_finite(),
                    &format!("capture_entry_micro_snap failed finite 0.0 guard: {snap:?}"),
                )?;
            }
        }
    }

    // Causal E2E runner with M3CycleV2 Tier100, >= 16m 1m books, BTC oracle ticks, Bybit trades, asymmetric L5
    let dir = TempDirGuard::new("t1_bv03b")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![policy_for(ArmId::M3CycleV2)],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    let (bid_l5_e8, ask_l5_e8) = (50_000 * E8_128, 120_000 * E8_128);
    let asym_l5 = (bid_l5_e8, ask_l5_e8);
    let px = 100 * E8;
    let tick = 100_000;

    // Seed 18 distinct 1-minute buckets on SOLUSDT with zig-zag drift so er_5m in (0, 1) and sigma_15m_bps > 0
    let mut t = MIN;
    let mut cur_px = 99 * E8 + 50_000_000;
    for m in 0_i64..18 {
        let step = if m % 3 == 1 { -1_000_000 } else { 4_000_000 };
        cur_px += step;
        let ts = t + m * MIN;
        run.process_event(&ev_book_l5(
            ts,
            "SOLUSDT",
            (cur_px, cur_px + tick, 1_000 * E8, 1_000 * E8),
            asym_l5,
        ))?;
        run.process_event(&ev_obbo(ts, "SOLUSDT", cur_px, cur_px + tick))?;
    }
    t += 18 * MIN;

    // Move BTC oracle +8 bps within 10s before Long entry fill (passes BtcGuard cleanly!)
    let btc0 = 50_000 * E8;
    let btc_up = 50_040 * E8;
    let exp_btc_up = 10_000.0
        * (((btc_up as f64) + 0.5 * (E8 as f64)) / ((btc0 as f64) + 0.5 * (E8 as f64))).ln();
    run.process_event(&ev_obbo(t, ORACLE_SYMBOL, btc0, btc0 + E8))?;
    run.process_event(&ev_otrade(t + MS, ORACLE_SYMBOL, Side::Long, btc0, 10 * E8))?;
    run.process_event(&ev_obbo(t + 4 * SEC, ORACLE_SYMBOL, btc_up, btc_up + E8))?;
    // Seed a Bybit buy trade within 10s so entry_tfi_10s is well-defined and non-zero
    run.process_event(&ev_trade(
        t + 4 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        2_000 * E8,
    ))?;

    let t_after_long = open_pos_l5(
        &mut run,
        (t, "SOLUSDT", Side::Long),
        (px, tick, 1_000 * E8),
        asym_l5,
    )?;
    t = close_side_tp(
        &mut run,
        t_after_long + 2 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        tick,
    )?;

    // Advance 2 minutes, keep asymmetric L5, move BTC oracle -8 bps within 10s before Short entry fill
    t += 2 * MIN;
    let btc_dn = 50_000 * E8;
    let exp_btc_dn = 10_000.0
        * (((btc_dn as f64) + 0.5 * (E8 as f64)) / ((btc_up as f64) + 0.5 * (E8 as f64))).ln();
    run.process_event(&ev_obbo(t, ORACLE_SYMBOL, btc_up, btc_up + E8))?;
    run.process_event(&ev_otrade(
        t + MS,
        ORACLE_SYMBOL,
        Side::Short,
        btc_up,
        10 * E8,
    ))?;
    run.process_event(&ev_obbo(t + 4 * SEC, ORACLE_SYMBOL, btc_dn, btc_dn + E8))?;
    run.process_event(&ev_trade(
        t + 4 * SEC,
        "SOLUSDT",
        Side::Short,
        px,
        2_000 * E8,
    ))?;

    let t_after_short = open_pos_l5(
        &mut run,
        (t, "SOLUSDT", Side::Short),
        (px, tick, 1_000 * E8),
        asym_l5,
    )?;
    let _ = close_side_tp(
        &mut run,
        t_after_short + 2 * SEC,
        "SOLUSDT",
        Side::Short,
        px,
        tick,
    )?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "t1 drift != 0")?;

    let trades_path = dir
        .0
        .join(policy_for(ArmId::M3CycleV2).vault_dir_name())
        .join("trades.jsonl");
    let trades: Vec<VaultTradeRecord> = read_jsonl(&trades_path)?;
    let raw_trades: Vec<Value> = read_jsonl(&trades_path)?;
    check(
        trades.len() == 2 && raw_trades.len() == 2,
        &format!(
            "expected 2 closed trades (Long + Short), got {}",
            trades.len()
        ),
    )?;

    let tr_long = trades
        .iter()
        .find(|tr| tr.side == Side::Long)
        .ok_or("missing Long trade")?;
    let tr_short = trades
        .iter()
        .find(|tr| tr.side == Side::Short)
        .ok_or("missing Short trade")?;

    let bv03b_keys = [
        "entry_tfi_10s",
        "entry_er_5m",
        "entry_sigma_15m_bps",
        "entry_btc_u_bps",
        "entry_same_l5_usd",
    ];
    for raw in &raw_trades {
        for k in bv03b_keys {
            let v = raw
                .get(k)
                .and_then(Value::as_f64)
                .ok_or_else(|| format!("missing or non-f64 key {k} in trades.jsonl: {raw}"))?;
            check(
                v.is_finite() && v != 0.0,
                &format!("raw JSON {k} must be finite non-zero, got {v}"),
            )?;
        }
    }

    let check_common = |tr: &VaultTradeRecord, label: &str| -> TestResult {
        let s = tr.entry_snap;
        check(
            s.entry_tfi_10s.is_finite()
                && s.entry_tfi_10s != 0.0
                && (-1.0..=1.0).contains(&s.entry_tfi_10s)
                && s.entry_er_5m.is_finite()
                && s.entry_er_5m > 0.0
                && s.entry_er_5m <= 1.0
                && s.entry_sigma_15m_bps.is_finite()
                && s.entry_sigma_15m_bps > 0.0
                && s.entry_btc_u_bps.is_finite()
                && s.entry_same_l5_usd.is_finite(),
            &format!("{label} BV-03B fields out of range: {s:?}"),
        )
    };
    check_common(tr_long, "Long")?;
    check_common(tr_short, "Short")?;

    // Strict side symmetry: Long uses bid_l5 ($50,000), Short uses ask_l5 ($120,000)
    let bid_l5_usd = (bid_l5_e8 as f64) / (E8_128 as f64);
    let ask_l5_usd = (ask_l5_e8 as f64) / (E8_128 as f64);
    check(
        (f64::from(tr_long.entry_snap.entry_same_l5_usd) - bid_l5_usd).abs() < 1e-2
            && (f64::from(tr_long.entry_snap.entry_same_l5_usd) - ask_l5_usd).abs() > 1_000.0
            && (f64::from(tr_long.entry_snap.entry_btc_u_bps) - exp_btc_up).abs() < 0.05
            && tr_long.entry_snap.entry_btc_u_bps > 0.0,
        &format!(
            "Long entry_same_l5_usd/btc_u mismatch: snap={:?} exp_l5={bid_l5_usd} exp_btc={exp_btc_up}",
            tr_long.entry_snap
        ),
    )?;
    check(
        (f64::from(tr_short.entry_snap.entry_same_l5_usd) - ask_l5_usd).abs() < 1e-2
            && (f64::from(tr_short.entry_snap.entry_same_l5_usd) - bid_l5_usd).abs() > 1_000.0
            && (f64::from(tr_short.entry_snap.entry_btc_u_bps) - exp_btc_dn).abs() < 0.05
            && tr_short.entry_snap.entry_btc_u_bps < 0.0,
        &format!(
            "Short entry_same_l5_usd/btc_u mismatch: snap={:?} exp_l5={ask_l5_usd} exp_btc={exp_btc_dn}",
            tr_short.entry_snap
        ),
    )?;

    // Serde retrocompat: legacy V4.3-J VaultTradeRecord missing all 5 BV-03B keys defaults to 0.0
    let mut legacy_val = serde_json::to_value(tr_long)?;
    let obj = legacy_val
        .as_object_mut()
        .ok_or("VaultTradeRecord JSON must be object")?;
    for k in bv03b_keys {
        obj.remove(k);
    }
    let dec: VaultTradeRecord = serde_json::from_value(legacy_val)?;
    check(
        dec.entry_snap.entry_tfi_10s == 0.0
            && dec.entry_snap.entry_er_5m == 0.0
            && dec.entry_snap.entry_sigma_15m_bps == 0.0
            && dec.entry_snap.entry_btc_u_bps == 0.0
            && dec.entry_snap.entry_same_l5_usd == 0.0,
        &format!(
            "legacy VaultTradeRecord BV-03B defaults failed: {:?}",
            dec.entry_snap
        ),
    )?;
    Ok(())
}

#[test]
fn test_2_tid02_canonical_trade_id_in_prune_and_funding() -> TestResult {
    // M4Target01 Tier100 has surgical pruning L0 (AntiStub) + L1 (BreakevenDecay) + L2A (Emergency).
    // Keep E_realizable < target (+$0.10) throughout so all 3 prune rules and funding settlements fire cleanly.
    let dir = TempDirGuard::new("t2_tid02")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![policy_for(ArmId::M4Target01)],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    let px = 100 * E8;
    let tick = 100_000;

    // Open 3 positions in strict order:
    //   1) SOLUSDT  (full clip) -> will close LAST via BreakevenDecay (L1) after 8h
    //   2) DOGEUSDT (full clip) -> will close 2nd  via Emergency (L2A) at ~35m
    //   3) AVAXUSDT (stub 0.03 = $3 < 15% of $32.81) -> will close 1st via AntiStub (L0) at ~31m
    let mut t = 10 * SEC;
    t = open_pos_causal(&mut run, t, "SOLUSDT", Side::Long, px, tick, 1_000 * E8)?;
    t = open_pos_causal(
        &mut run,
        t + 5 * SEC,
        "DOGEUSDT",
        Side::Long,
        px,
        tick,
        1_000 * E8,
    )?;
    t = open_pos_causal(
        &mut run,
        t + 5 * SEC,
        "AVAXUSDT",
        Side::Long,
        px,
        tick,
        3_000_000,
    )?;

    // Dip SOLUSDT & DOGEUSDT slightly (-20 bps) so E_realizable never crosses +10 bps Target01
    t += 5 * SEC;
    let dip20 = px - (px * 20) / 10_000;
    for sym in ["SOLUSDT", "DOGEUSDT"] {
        run.process_event(&ev_book(
            t,
            sym,
            dip20,
            dip20 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }

    // Advance 15 pulses (pulse_seq == 15 -> emits open_snap_15m.jsonl while ALL 3 are open!)
    for _ in 0..15 {
        t += 61 * SEC;
        run.process_event(&ev_obbo(t, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    }

    // Emit funding settlements on ALL 3 open positions
    t += 5 * SEC;
    for (idx, sym) in ["SOLUSDT", "DOGEUSDT", "AVAXUSDT"].iter().enumerate() {
        run.process_event(&ev_funding(
            t + (idx as i64) * SEC,
            sym,
            0.0001,
            px,
            px,
            true,
        ))?;
    }

    // At 32m: AVAXUSDT stub (age > 1800s, cost == 0) triggers AntiStub maker_bbo_evict -> 65s later taker_fallback_close!
    t = 32 * MIN;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        px,
        px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += 65 * SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        px,
        px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Next book releases in-flight TakerClose for AVAXUSDT
    t += SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        px,
        px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // At 36m: DOGEUSDT drops -1050 bps (dist_liq ~ 8.95% <= 10%) -> triggers Emergency (L2A) taker close!
    t = 36 * MIN;
    let emg_px = px - (px * 1_050) / 10_000;
    run.process_event(&ev_book(
        t,
        "DOGEUSDT",
        emg_px,
        emg_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += SEC;
    run.process_event(&ev_book(
        t,
        "DOGEUSDT",
        emg_px,
        emg_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // At 8h + 10m: SOLUSDT drops -180 bps (age > 8h, MAE > 120 bps) -> triggers BreakevenDecay (L1)!
    t = 8 * HOUR + 10 * MIN;
    let be_dip = px - (px * 180) / 10_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        be_dip,
        be_dip + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Second funding settlement on SOLUSDT after BreakevenDecay requote
    t += 5 * SEC;
    run.process_event(&ev_funding(t, "SOLUSDT", 0.0001, be_dip, be_dip, true))?;
    // Rally SOLUSDT to +10 bps and fill the requoted BreakevenDecay TP (~+4 bps + funding shift)
    t += 5 * SEC;
    let be_exit = px + (px * 10) / 10_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        be_exit - tick,
        be_exit + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_trade(
        t + 10 * MS,
        "SOLUSDT",
        Side::Long,
        be_exit + tick,
        10_000 * E8,
    ))?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "t2 drift != 0")?;

    let vdir = dir.0.join(policy_for(ArmId::M4Target01).vault_dir_name());
    let snaps: Vec<OpenSnap15mRecord> = read_jsonl(&vdir.join("open_snap_15m.jsonl"))?;
    let trades: Vec<VaultTradeRecord> = read_jsonl(&vdir.join("trades.jsonl"))?;
    let events: Vec<Value> = read_jsonl(&vdir.join("events.jsonl"))?;

    check(!snaps.is_empty(), "expected open_snap_15m record")?;
    check(
        trades.len() == 3,
        &format!("expected 3 closed trades, got {}", trades.len()),
    )?;

    // Build canonical trade_id map from open_snap_15m AND verify out-of-order close in trades.jsonl
    let snap_map: BTreeMap<String, u64> = snaps
        .iter()
        .flat_map(|s| s.positions.iter())
        .map(|p| (p.symbol.clone(), p.trade_id))
        .collect();
    let tid_sol = *snap_map
        .get("SOLUSDT")
        .ok_or("SOLUSDT missing from open_snap_15m")?;
    let tid_doge = *snap_map
        .get("DOGEUSDT")
        .ok_or("DOGEUSDT missing from open_snap_15m")?;
    let tid_avax = *snap_map
        .get("AVAXUSDT")
        .ok_or("AVAXUSDT missing from open_snap_15m")?;
    check(
        tid_sol > 0 && tid_doge > tid_sol && tid_avax > tid_doge,
        &format!("unexpected open_snap_15m tids: sol={tid_sol} doge={tid_doge} avax={tid_avax}"),
    )?;

    // Close order MUST be AVAX (3), DOGE (2), SOL (1) -> proves open_trade_id != close_order_seq!
    check(
        trades[0].symbol == "AVAXUSDT"
            && trades[0].trade_id == tid_avax
            && trades[0].exit_reason == ExitReason::PruneAntiStub
            && trades[1].symbol == "DOGEUSDT"
            && trades[1].trade_id == tid_doge
            && trades[1].exit_reason == ExitReason::PruneEmergency
            && trades[2].symbol == "SOLUSDT"
            && trades[2].trade_id == tid_sol
            && trades[2].prune_rule == "BreakevenDecay",
        &format!(
            "out-of-order canonical trade_id mismatch in trades.jsonl: {:?}",
            trades
                .iter()
                .map(|tr| (&tr.symbol, tr.trade_id, tr.exit_reason, &tr.prune_rule))
                .collect::<Vec<_>>()
        ),
    )?;
    let trade_tid_by_sym: BTreeMap<&str, u64> = trades
        .iter()
        .map(|tr| (tr.symbol.as_str(), tr.trade_id))
        .collect();

    // Every FundingSettlement event MUST deserialize via VaultEventRecord and match trades.jsonl & open_snap_15m.jsonl
    let mut funding_syms: BTreeSet<String> = BTreeSet::new();
    let mut funding_count = 0usize;
    for ev_v in &events {
        if ev_v["event_type"] == "funding_settlement" {
            let dec: VaultEventRecord = serde_json::from_value(ev_v.clone())?;
            if let VaultEventRecord::FundingSettlement {
                trade_id, symbol, ..
            } = dec
            {
                funding_count += 1;
                let exp_tr = trade_tid_by_sym
                    .get(symbol.as_str())
                    .copied()
                    .ok_or_else(|| format!("FundingSettlement for unknown symbol {symbol}"))?;
                let exp_snap = snap_map.get(&symbol).copied().ok_or_else(|| {
                    format!("FundingSettlement symbol {symbol} missing from snap")
                })?;
                check(
                    trade_id > 0 && trade_id == exp_tr && trade_id == exp_snap,
                    &format!(
                        "FundingSettlement trade_id mismatch for {symbol}: got {trade_id}, exp {exp_tr}/{exp_snap}"
                    ),
                )?;
                funding_syms.insert(symbol);
            }
        }
    }
    check(
        funding_count >= 4 && funding_syms.len() == 3,
        &format!("expected >= 4 FundingSettlement events across 3 symbols, got {funding_count} / {funding_syms:?}"),
    )?;

    // Every PruneAction event MUST have trade_id > 0 matching 1:1 AND cover all 3 PruneRule variants
    let mut seen_rules: BTreeSet<&'static str> = BTreeSet::new();
    for ev_v in &events {
        if ev_v["event_type"] == "prune_action" {
            let trade_id = ev_v["trade_id"]
                .as_u64()
                .ok_or_else(|| format!("PruneAction missing u64 trade_id: {ev_v}"))?;
            let symbol = ev_v["symbol"]
                .as_str()
                .ok_or_else(|| format!("PruneAction missing symbol: {ev_v}"))?;
            let rule: PruneRule = serde_json::from_value(ev_v["rule"].clone())?;
            let exp_tr = trade_tid_by_sym
                .get(symbol)
                .copied()
                .ok_or_else(|| format!("PruneAction for unknown symbol {symbol}"))?;
            let exp_snap = snap_map
                .get(symbol)
                .copied()
                .ok_or_else(|| format!("PruneAction symbol {symbol} missing from snap"))?;
            check(
                trade_id > 0 && trade_id == exp_tr && trade_id == exp_snap,
                &format!(
                    "PruneAction({rule:?}) trade_id mismatch for {symbol}: got {trade_id}, exp {exp_tr}/{exp_snap}"
                ),
            )?;
            seen_rules.insert(rule.as_str());
        }
    }
    for req_rule in [
        PruneRule::AntiStub,
        PruneRule::BreakevenDecay,
        PruneRule::Emergency,
    ] {
        check(
            seen_rules.contains(req_rule.as_str()),
            &format!("missing PruneAction rule {req_rule:?}; seen={seen_rules:?}"),
        )?;
    }

    // Serde retrocompat: legacy FundingSettlement JSON without "trade_id" defaults to 0.
    // Note: VaultEventRecord::PruneAction has i128 fields inside an internally-tagged enum without de_i128;
    // verify PruneAction round-trip serialization emits trade_id and FundingSettlement deserializes cleanly.
    let legacy_fund_json = r#"{"event_type":"funding_settlement","ts_ns":2000,"arm":"M4Target01","tier":"Tier100","symbol":"SOLUSDT","funding_rate":0.0001,"mark_price_e8":10000000000,"funding_cost_e8":1000,"cumulative_position_funding_e8":1000}"#;
    let dec_fund: VaultEventRecord = serde_json::from_str(legacy_fund_json)?;
    check(
        matches!(
            dec_fund,
            VaultEventRecord::FundingSettlement { trade_id: 0, .. }
        ),
        &format!("legacy FundingSettlement trade_id default failed: {dec_fund:?}"),
    )?;
    let prune_ser = serde_json::to_value(&VaultEventRecord::PruneAction {
        ts_ns: 1000,
        arm: ArmId::M4Target01,
        tier: CapitalTier::tier100(),
        trade_id: 0,
        symbol: "SOLUSDT".into(),
        side: Side::Long,
        rule: PruneRule::AntiStub,
        action: "maker_bbo_evict".into(),
        cost_e8: 0,
        fill_ratio: 0.1,
        age_secs: 1805.0,
        mae_bps: 5.0,
        dist_liq_pct: 19.4,
        sinking_fund_e8: 0,
    })?;
    check(
        prune_ser["event_type"] == "prune_action" && prune_ser["trade_id"] == 0,
        &format!("PruneAction serialization contract failed: {prune_ser}"),
    )?;
    Ok(())
}

#[test]
fn test_3_ls01_engine_version_and_open_positions_untrimmed() -> TestResult {
    check(
        VORTEX_ENGINE_VERSION == "v4.3.1",
        &format!("unexpected VORTEX_ENGINE_VERSION: {VORTEX_ENGINE_VERSION}"),
    )?;

    // Unit-check build_open_positions fill_ratio_bps: 0 when target_notional_e8 <= 0, clamped 10_000 on overfill
    {
        let mut ledger = PortfolioLedger::new(ArmId::M3CycleV2, CapitalTier::tier100());
        let px = 100 * E8;
        let qty = 50_000_000; // 0.50 SOL = $50 notional
        ledger.apply_entry_fill("SOLUSDT", Side::Long, px, qty, false, 10 * SEC)?;
        let fifo = FifoDualClockEngine::new(0.0);
        let gtp = BTreeMap::new();
        let mut books = BTreeMap::new();
        books.insert("SOLUSDT".to_owned(), (px, px + 100_000));
        let specs = BTreeMap::new();
        let sig_eng = SignalEngine::new();
        let policy = policy_for(ArmId::M3CycleV2);

        // Case A: target_notional_e8 == 0 -> fill_ratio_bps == 0
        let empty_forensics = ForensicTracker::default();
        let views_zero = build_open_positions(
            &ledger,
            &fifo,
            &gtp,
            &empty_forensics,
            policy,
            (&books, &specs, &sig_eng, 15 * SEC),
        )?;
        check(
            views_zero.len() == 1 && views_zero[0].fill_ratio_bps == 0,
            &format!("expected fill_ratio_bps == 0 for target<=0, got {views_zero:?}"),
        )?;

        // Case B: overfill (filled $50 > target $25) -> clamped at 10_000
        let mut over_forensics = ForensicTracker::default();
        let dummy_sig = EntrySignal {
            symbol: "SOLUSDT".into(),
            side: Side::Long,
            score_3f: 0.5,
            ofi_l1: 0.5,
            tfi_5s: 0.5,
            l2_geom: 0.5,
            u_bps: 1.0,
            binance_tfi_5s: 0.5,
            eta_t: 0.1,
            deta_dt: 0.0,
            r_signed: 0.1,
            spread_bps: 1.0,
            sigma_60s_bps: 20.0,
            u_btc_10s_bps: 0.0,
            tfi_btc_5s: 0.0,
            bid_e8: px,
            ask_e8: px + 100_000,
            bid_qty_e8: 100 * E8,
            ask_qty_e8: 100 * E8,
        };
        let dummy_spec = InstrumentSpecE8 {
            symbol: "SOLUSDT".into(),
            tick_size_e8: 100_000,
            qty_step_e8: 100_000,
            min_order_qty_e8: 100_000,
            min_notional_e8: 5 * E8_128,
            funding_interval_mins: 480,
        };
        over_forensics.record_entry_micro(
            &dummy_sig,
            &dummy_spec,
            1.0,
            (0, 0, 10 * SEC, 25 * E8_128),
        );
        over_forensics.on_entry_fill("SOLUSDT", 10 * SEC, true, 77);
        let views_over = build_open_positions(
            &ledger,
            &fifo,
            &gtp,
            &over_forensics,
            policy,
            (&books, &specs, &sig_eng, 15 * SEC),
        )?;
        check(
            views_over.len() == 1
                && views_over[0].fill_ratio_bps == 10_000
                && views_over[0].trade_id == 77,
            &format!("expected fill_ratio_bps == 10_000 on overfill, got {views_over:?}"),
        )?;
    }

    // Causal E2E runner with vaults + live_matrix enabled
    let dir = TempDirGuard::new("t3_ls01")?;
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![policy_for(ArmId::M3CycleV2)],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    // Open SOLUSDT Long with ~40% partial fill: Tier100 clip = $32.8125 -> 0.131 SOL = $13.10 (~40%)
    let px = 100 * E8;
    let tick = 100_000;
    let partial_qty = 13_100_000_i64;
    let mut t = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        tick,
        partial_qty,
    )?;

    // Apply funding settlement -> exact non-zero open_fund_e8
    t += 2 * SEC;
    run.process_event(&ev_funding(t, "SOLUSDT", 0.0005, px, px, true))?;

    // Move price adversely -300 bps ($97.00) -> historical MAE ~ 300 bps, then bounce partially to -100 bps ($99.00)
    t += 2 * SEC;
    let dip_px = px - (px * 300) / 10_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        dip_px,
        dip_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += 2 * SEC;
    let bounce_px = px - (px * 100) / 10_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bounce_px,
        bounce_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Emit 60s pulse while position is still open
    let _ = pulse_oracle(&mut run, t)?;

    // Inspect latest_state.json AND live_matrix.json
    let latest_raw: Value = read_json(&dir.0.join("latest_state.json"))?;
    let latest: VaultLatestState = read_json(&dir.0.join("latest_state.json"))?;
    let live_raw: Value = read_json(&live_path)?;
    check(
        latest_raw["engine_version"] == "v4.3.1"
            && latest.engine_version == "v4.3.1"
            && live_raw["engine_version"] == "v4.3.1",
        &format!(
            "engine_version mismatch: latest={:?} live={:?}",
            latest_raw["engine_version"], live_raw["engine_version"]
        ),
    )?;

    let op = latest
        .open_positions
        .iter()
        .find(|p| {
            p.arm == ArmId::M3CycleV2 && p.tier == CapitalTier::tier100() && p.symbol == "SOLUSDT"
        })
        .ok_or("missing open SOLUSDT position in latest_state.json")?
        .clone();

    // Expected exact entry fee (VIP-0 maker 2 bps) and funding cost (0.0005 * notional)
    let filled_not_e8 = InstrumentSpecE8::notional_e8(op.entry_px_e8, op.qty_e8);
    let exp_fee_e8 = leg_fee_e8(
        NotionalE8::new(filled_not_e8)?,
        FeeSchedule::bybit_vip0().maker_bps,
    )?;
    let exp_mae_dip_bps =
        10_000.0 * ((px as f64 - ((dip_px + dip_px + tick) as f64) * 0.5) / (px as f64));
    check(
        op.trade_id > 0
            && op.open_fund_e8 > 0
            && op.open_fee_e8 == exp_fee_e8
            && op.open_fee_e8 > 0
            && op.fill_ratio_bps > 0
            && op.fill_ratio_bps < 10_000
            && op.mae_bps.is_finite()
            && (op.mae_bps - exp_mae_dip_bps).abs() < 1.0
            && op.mae_bps > 250.0,
        &format!(
            "open_positions LS-01 fields invalid: op={op:?} exp_fee={exp_fee_e8} exp_mae={exp_mae_dip_bps}"
        ),
    )?;

    // Finish runner -> verify summary_all.json engine_version AND EOF closed trade parity
    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "t3 drift != 0")?;
    let sum_raw: Value = read_json(&dir.0.join("summary_all.json"))?;
    let sum_all: VaultSummaryAll = read_json(&dir.0.join("summary_all.json"))?;
    check(
        sum_raw["engine_version"] == "v4.3.1" && sum_all.engine_version == "v4.3.1",
        &format!(
            "summary_all engine_version mismatch: {:?}",
            sum_raw["engine_version"]
        ),
    )?;

    let trades: Vec<VaultTradeRecord> = read_jsonl(
        &dir.0
            .join(policy_for(ArmId::M3CycleV2).vault_dir_name())
            .join("trades.jsonl"),
    )?;
    check(trades.len() == 1, "expected 1 EOF closed trade")?;
    let tr = &trades[0];
    let exp_fr_bps = ((tr.filled_notional_e8.saturating_mul(10_000)) / tr.target_notional_e8)
        .clamp(0, 10_000) as u32;
    check(
        op.trade_id == tr.trade_id
            && op.open_fund_e8 == tr.funding_e8
            && op.open_fee_e8 == tr.fee_in_e8
            && op.fill_ratio_bps == exp_fr_bps
            && (op.mae_bps - tr.mae_bps).abs() < 1e-6,
        &format!(
            "open_positions vs EOF trades.jsonl parity failed: op={op:?} tr_tid={} tr_fund={} tr_fee_in={} exp_fr_bps={exp_fr_bps} tr_mae={}",
            tr.trade_id, tr.funding_e8, tr.fee_in_e8, tr.mae_bps
        ),
    )?;

    // Serde retrocompat: legacy VaultLatestState, VaultSummaryAll, OpenPositionView missing new keys
    let mut leg_op_v = serde_json::to_value(&op)?;
    if let Some(m) = leg_op_v.as_object_mut() {
        for k in [
            "trade_id",
            "open_fund_e8",
            "open_fee_e8",
            "fill_ratio_bps",
            "mae_bps",
        ] {
            m.remove(k);
        }
    }
    let dec_op: OpenPositionView = serde_json::from_value(leg_op_v)?;
    check(
        dec_op.trade_id == 0
            && dec_op.open_fund_e8 == 0
            && dec_op.open_fee_e8 == 0
            && dec_op.fill_ratio_bps == 0
            && dec_op.mae_bps == 0.0,
        &format!("legacy OpenPositionView defaults failed: {dec_op:?}"),
    )?;

    let mut leg_lat_v = latest_raw;
    if let Some(m) = leg_lat_v.as_object_mut() {
        m.remove("engine_version");
        if let Some(arr) = m.get_mut("open_positions").and_then(Value::as_array_mut) {
            for item in arr {
                if let Some(im) = item.as_object_mut() {
                    for k in [
                        "trade_id",
                        "open_fund_e8",
                        "open_fee_e8",
                        "fill_ratio_bps",
                        "mae_bps",
                    ] {
                        im.remove(k);
                    }
                }
            }
        }
    }
    let dec_lat: VaultLatestState = serde_json::from_value(leg_lat_v)?;
    check(
        dec_lat.engine_version.is_empty()
            && dec_lat
                .open_positions
                .iter()
                .all(|p| p.trade_id == 0 && p.fill_ratio_bps == 0 && p.mae_bps == 0.0),
        "legacy VaultLatestState retrocompat failed",
    )?;

    let mut leg_sum_v = sum_raw;
    if let Some(m) = leg_sum_v.as_object_mut() {
        m.remove("engine_version");
    }
    let dec_sum: VaultSummaryAll = serde_json::from_value(leg_sum_v)?;
    check(
        dec_sum.engine_version.is_empty(),
        "legacy VaultSummaryAll retrocompat failed",
    )?;
    Ok(())
}

fn check_rc02_unit_invariants() -> TestResult {
    check(
        size_of::<CycleExtremaState>() == 64 && size_of::<CycleExtremaState>() <= 64,
        &format!(
            "CycleExtremaState size_of mismatch: {}",
            size_of::<CycleExtremaState>()
        ),
    )?;
    let mut ext = CycleExtremaState::new();
    check(
        !ext.is_due_1hz(0) && !ext.is_due_1hz(-1) && ext.is_due_1hz(SEC),
        "initial is_due_1hz bounds failed",
    )?;
    let t0 = 10 * SEC + 100 * MS;
    ext.observe(t0, 500, None);
    check(
        !ext.is_due_1hz(10 * SEC + 900 * MS)
            && ext.is_due_1hz(11 * SEC)
            && ext.cycle_peak_realizable_gain_e8 == 500
            && ext.cycle_min_realizable_gain_e8 == 500
            && ext.cycle_peak_ts_ns == t0
            && ext.cycle_min_ratio_post24h_bps.is_none(),
        &format!("first observe mismatch: {ext:?}"),
    )?;
    ext.observe(11 * SEC, -200, Some(2_500));
    ext.observe(12 * SEC, 500, Some(3_000)); // tie on peak -> peak_ts MUST NOT change
    ext.observe(13 * SEC, 900, Some(1_800));
    check(
        ext.cycle_peak_realizable_gain_e8 == 900
            && ext.cycle_min_realizable_gain_e8 == -200
            && ext.cycle_peak_ts_ns == 13 * SEC
            && ext.cycle_min_ratio_post24h_bps == Some(1_800),
        &format!("causal peak/min/ratio update mismatch: {ext:?}"),
    )?;
    // Post-reset surplus -> gain_post == 0
    ext.reset_for_new_cycle(20 * SEC, 105 * E8_128, 100 * E8_128);
    check(
        ext.cycle_peak_realizable_gain_e8 == 0
            && ext.cycle_min_realizable_gain_e8 == 0
            && ext.cycle_peak_ts_ns == 20 * SEC
            && ext.cycle_min_ratio_post24h_bps.is_none(),
        &format!("surplus reset failed: {ext:?}"),
    )?;
    // Post-reset deficit -> gain_post == op_post - w_base_new < 0
    ext.reset_for_new_cycle(30 * SEC, 95 * E8_128, 100 * E8_128);
    check(
        ext.cycle_peak_realizable_gain_e8 == -5 * E8_128
            && ext.cycle_min_realizable_gain_e8 == -5 * E8_128
            && ext.cycle_peak_ts_ns == 30 * SEC
            && ext.cycle_min_ratio_post24h_bps.is_none(),
        &format!("deficit reset failed: {ext:?}"),
    )?;
    Ok(())
}

fn check_rc02_e2e_v2_and_refs() -> TestResult {
    let dir = TempDirGuard::new("t4_rc02_v2_refs")?;
    let tier = CapitalTier::tier100();
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![
            policy_for(ArmId::M3CycleV2),
            policy_for(ArmId::M3Ref),
            policy_for(ArmId::M5HeavyRef),
            policy_for(ArmId::M4Ref),
        ],
        &[tier],
    );
    // Deliberately NO live_matrix enabled -> proves RC-02 independence from --live-matrix-path!
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    let (px, tick) = (100 * E8, 100_000);
    let mut t = 10 * SEC;

    // 32 TP wins on SOLUSDT (~+$1.36 > G_min = $1.00) while still < 24h (LOCKED_24H)
    for _ in 0..32 {
        let te = open_pos_causal(&mut run, t, "SOLUSDT", Side::Long, px, tick, 1_000 * E8)?;
        t = close_side_tp(&mut run, te + 2 * SEC, "SOLUSDT", Side::Long, px, tick)?;
        t += 10 * SEC;
    }

    // Open AVAXUSDT red (-95 bps, MAE < 120 bps so L1 BreakevenDecay will NOT fire after 8h!)
    let t_red = open_pos_causal(&mut run, t, "AVAXUSDT", Side::Long, px, tick, 1_000 * E8)?;
    t = t_red + 35 * MIN; // mature red (> 30m baby immunity)
    let dip95 = px - (px * 95) / 10_000;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        dip95,
        dip95 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let _ = pulse_oracle(&mut run, t)?;

    // Verify LOCKED_24H: peak tracked, cycle_min_ratio_post24h_bps == None, Refs all 0/0/0/None
    let locked_raw: Value = read_json(&dir.0.join("latest_state.json"))?;
    let locked_st: VaultLatestState = read_json(&dir.0.join("latest_state.json"))?;
    let v2_locked = find_snap(&locked_st, ArmId::M3CycleV2, tier)?;
    check(
        v2_locked
            .cycle_flush
            .as_ref()
            .is_some_and(|c| c.cycle_state == "LOCKED_24H")
            && v2_locked.cycle_peak_realizable_gain_e8 > 0
            && v2_locked.cycle_peak_ts_ns > 0
            && v2_locked.cycle_min_ratio_post24h_bps.is_none(),
        &format!("M3CycleV2 LOCKED_24H extrema invalid: {v2_locked:?}"),
    )?;
    for ref_arm in [ArmId::M3Ref, ArmId::M5HeavyRef, ArmId::M4Ref] {
        let rs = find_snap(&locked_st, ref_arm, tier)?;
        check(
            rs.cycle_peak_realizable_gain_e8 == 0
                && rs.cycle_peak_ts_ns == 0
                && rs.cycle_min_realizable_gain_e8 == 0
                && rs.cycle_min_ratio_post24h_bps.is_none(),
            &format!("Ref arm {ref_arm:?} must have 0/0/0/None extrema: {rs:?}"),
        )?;
        let raw_ref = locked_raw["snapshots"]
            .as_array()
            .and_then(|arr| {
                arr.iter().find(|v| {
                    serde_json::from_value::<ArmId>(v["arm"].clone()).ok() == Some(ref_arm)
                })
            })
            .ok_or("missing raw ref snapshot")?;
        check(
            raw_ref.get("cycle_min_ratio_post24h_bps").is_none(),
            &format!("Ref arm {ref_arm:?} raw JSON must omit cycle_min_ratio_post24h_bps"),
        )?;
    }

    // Advance past 24h (WATCHING, theta = 10% = 1000 bps) with ratio dropping ~24% -> ~18% (still watching!)
    t = LOCKED_24H_NS + 10 * MIN;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        dip95,
        dip95 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let dip70 = px - (px * 70) / 10_000;
    t += 5 * SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        dip70,
        dip70 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = pulse_oracle(&mut run, t)?;

    let watch_st: VaultLatestState = read_json(&dir.0.join("latest_state.json"))?;
    let v2_watch = find_snap(&watch_st, ArmId::M3CycleV2, tier)?;
    let r_watch = v2_watch
        .cycle_min_ratio_post24h_bps
        .ok_or("expected Some(cycle_min_ratio_post24h_bps) while WATCHING post-24h")?;
    check(
        v2_watch
            .cycle_flush
            .as_ref()
            .is_some_and(|c| c.cycle_state == "WATCHING")
            && v2_watch.cycles_completed == 0
            && r_watch > 1_000
            && r_watch < 3_500,
        &format!("M3CycleV2 WATCHING ratio invalid: r={r_watch} snap={v2_watch:?}"),
    )?;

    // Bounce AVAXUSDT to -15 bps (ratio ~ 500 bps <= theta 1000 bps) -> trigger CycleFlushV2!
    t += 5 * SEC;
    let dip15 = px - (px * 15) / 10_000;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        dip15,
        dip15 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        dip15,
        dip15 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        dip15,
        dip15 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let _ = pulse_oracle(&mut run, t)?;

    let post_raw: Value = read_json(&dir.0.join("latest_state.json"))?;
    let post_st: VaultLatestState = read_json(&dir.0.join("latest_state.json"))?;
    let v2_c2 = find_snap(&post_st, ArmId::M3CycleV2, tier)?;

    let ev_path = dir
        .0
        .join(policy_for(ArmId::M3CycleV2).vault_dir_name())
        .join("events.jsonl");
    let raw_evs: Vec<Value> = read_jsonl(&ev_path)?;
    let cf_raw = raw_evs
        .iter()
        .find(|v| v["event_type"] == "cycle_flush" && v["cycle_num"] == 1)
        .ok_or("missing CycleFlush Cycle #1 for M3CycleV2")?;
    let cf: CycleFlushEvent = serde_json::from_value(cf_raw.clone())?;

    check(
        cf.variant == CycleFlushVariant::V2
            && cf.cycle_peak_realizable_gain_e8 > 0
            && cf.cycle_peak_ts_ns > 0
            && cf.cycle_min_realizable_gain_e8 <= cf.cycle_peak_realizable_gain_e8
            && cf.cycle_min_ratio_post24h_bps.is_some_and(|r| r <= r_watch),
        &format!("M3CycleV2 CycleFlush #1 extrema mismatch: {cf:?} r_watch={r_watch}"),
    )?;
    check(
        v2_c2.cycles_completed == 1
            && v2_c2.cycle_peak_realizable_gain_e8 == 0
            && v2_c2.cycle_min_realizable_gain_e8 == 0
            && v2_c2.cycle_peak_ts_ns == cf.ts_ns
            && v2_c2.cycle_min_ratio_post24h_bps.is_none(),
        &format!(
            "M3CycleV2 Cycle #2 reset mismatch: c2={v2_c2:?} flush_ts={}",
            cf.ts_ns
        ),
    )?;
    let raw_v2_c2 = post_raw["snapshots"]
        .as_array()
        .and_then(|arr| arr.iter().find(|v| v["arm"] == "M3CycleV2"))
        .ok_or("missing raw M3CycleV2 snapshot")?;
    check(
        raw_v2_c2.get("cycle_min_ratio_post24h_bps").is_none(),
        "M3CycleV2 Cycle #2 raw JSON must omit cycle_min_ratio_post24h_bps",
    )?;
    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "v2+refs drift != 0",
    )
}

fn check_rc02_e2e_target_and_manual() -> TestResult {
    // 1. CycleTargetFlush (M3Target01 Tier100, target +10 bps = +$0.10 = 10_000_000 E8)
    let dir_t = TempDirGuard::new("t4_rc02_target")?;
    let tier = CapitalTier::tier100();
    let mut run_t = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![policy_for(ArmId::M3Target01)],
        &[tier],
    );
    run_t.enable_vaults(&dir_t.0)?;
    seed_24_specs_and_books(&mut run_t, SEC)?;

    let (px, tick) = (100 * E8, 100_000);
    let mut t = open_pos_causal(
        &mut run_t,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        tick,
        1_000 * E8,
    )?;
    // Intra-cycle drawdown (-60 bps) across 1Hz boundary so cycle_min_realizable_gain_e8 < 0
    t += 2 * SEC;
    let dip60 = px - (px * 60) / 10_000;
    run_t.process_event(&ev_book(
        t,
        "SOLUSDT",
        dip60,
        dip60 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Intra-second rally (+45 bps -> uPnL > +$0.10 target) in the SAME second (t + 50ms):
    // proves forced pre-close extrema update captures peak >= target even within the same 1Hz second!
    let rally45 = px + (px * 45) / 10_000;
    run_t.process_event(&ev_book(
        t + 50 * MS,
        "SOLUSDT",
        rally45,
        rally45 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let _ = pulse_oracle(&mut run_t, t + SEC)?;

    let t_ev_path = dir_t
        .0
        .join(policy_for(ArmId::M3Target01).vault_dir_name())
        .join("events.jsonl");
    let t_raw_evs: Vec<Value> = read_jsonl(&t_ev_path)?;
    let target_gain_e8 = tier.initial_wallet_e8() * 10 / 10_000;
    let raw_t_cf = t_raw_evs
        .iter()
        .find(|v| v["event_type"] == "cycle_flush" && v["cycle_num"] == 1)
        .ok_or("missing raw cycle_flush for M3Target01")?;
    let t_cf: CycleFlushEvent = serde_json::from_value(raw_t_cf.clone())?;
    check(
        t_cf.variant == CycleFlushVariant::TargetMtmAll
            && t_cf.cycle_peak_realizable_gain_e8 >= target_gain_e8
            && t_cf.cycle_peak_ts_ns > 0
            && t_cf.cycle_min_realizable_gain_e8 < 0
            && t_cf.cycle_min_ratio_post24h_bps.is_none()
            && raw_t_cf.get("cycle_min_ratio_post24h_bps").is_none(),
        &format!("M3Target01 CycleFlush #1 extrema mismatch: {t_cf:?} target={target_gain_e8}"),
    )?;
    let t_post: VaultLatestState = read_json(&dir_t.0.join("latest_state.json"))?;
    let t_c2 = find_snap(&t_post, ArmId::M3Target01, tier)?;
    check(
        t_c2.cycles_completed == 1
            && t_c2.cycle_peak_realizable_gain_e8 == 0
            && t_c2.cycle_min_realizable_gain_e8 == 0
            && t_c2.cycle_peak_ts_ns == t_cf.ts_ns
            && t_c2.cycle_min_ratio_post24h_bps.is_none(),
        &format!("M3Target01 Cycle #2 reset mismatch: {t_c2:?}"),
    )?;
    check(
        run_t.finish(0)?.global_max_abs_drift_e8 == 0,
        "target drift != 0",
    )?;

    // 2. ManualCycleFlush (M4Manual Tier100): Cycle #1 surplus -> reset 0; Cycle #2 deficit -> reset < 0
    let dir_m = TempDirGuard::new("t4_rc02_manual")?;
    let cmd_dir = dir_m.0.join("cmds");
    let mut run_m = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![policy_for(ArmId::M4Manual)],
        &[tier],
    );
    run_m.enable_vaults(&dir_m.0)?;
    run_m.enable_manual_cmd_dir(&cmd_dir)?;
    seed_24_specs_and_books(&mut run_m, SEC)?;

    let mut tm = open_pos_causal(
        &mut run_m,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        tick,
        1_000 * E8,
    )?;
    tm = close_side_tp(&mut run_m, tm + 2 * SEC, "SOLUSDT", Side::Long, px, tick)?;
    tm += 2 * SEC;
    write_cmd_atomic(
        &cmd_dir,
        "01_flush_surplus",
        r#"{"cmd_id":"m-surplus-1","arm":"M4Manual","tier":"Tier100","action":"ManualCycleFlush"}"#,
    )?;
    run_m.process_event(&ev_obbo(tm, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    let m_after_c1: VaultLatestState = read_json(&dir_m.0.join("latest_state.json"))?;
    let m_c1_snap = find_snap(&m_after_c1, ArmId::M4Manual, tier)?;
    check(
        m_c1_snap.cycles_completed == 1
            && m_c1_snap.cycle_peak_realizable_gain_e8 == 0
            && m_c1_snap.cycle_min_realizable_gain_e8 == 0
            && m_c1_snap.cycle_peak_ts_ns == tm
            && m_c1_snap.cycle_min_ratio_post24h_bps.is_none(),
        &format!("M4Manual surplus Cycle #2 reset mismatch: {m_c1_snap:?}"),
    )?;

    // Cycle #2 deficit: open AVAXUSDT, drop -120 bps so op_wallet_post < w_base_new -> gain_post < 0!
    tm = open_pos_causal(
        &mut run_m,
        tm + 5 * SEC,
        "AVAXUSDT",
        Side::Long,
        px,
        tick,
        1_000 * E8,
    )?;
    tm += 2 * SEC;
    let dip120 = px - (px * 120) / 10_000;
    run_m.process_event(&ev_book(
        tm,
        "AVAXUSDT",
        dip120,
        dip120 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    tm += 2 * SEC;
    write_cmd_atomic(
        &cmd_dir,
        "02_flush_deficit",
        r#"{"cmd_id":"m-deficit-2","arm":"M4Manual","tier":"Tier100","action":"ManualCycleFlush"}"#,
    )?;
    run_m.process_event(&ev_obbo(tm, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    let m_after_c2: VaultLatestState = read_json(&dir_m.0.join("latest_state.json"))?;
    let m_c2_snap = find_snap(&m_after_c2, ArmId::M4Manual, tier)?;
    let exp_deficit_gp = m_c2_snap
        .wallet_e8
        .saturating_sub(m_c2_snap.cycle_start_w_op_e8)
        .min(0);
    check(
        exp_deficit_gp < 0
            && m_c2_snap.cycles_completed == 2
            && m_c2_snap.cycle_peak_realizable_gain_e8 == exp_deficit_gp
            && m_c2_snap.cycle_min_realizable_gain_e8 == exp_deficit_gp
            && m_c2_snap.cycle_peak_ts_ns == tm
            && m_c2_snap.cycle_min_ratio_post24h_bps.is_none(),
        &format!(
            "M4Manual deficit Cycle #3 reset mismatch: exp_gp={exp_deficit_gp} snap={m_c2_snap:?}"
        ),
    )?;

    let m_ev_path = dir_m
        .0
        .join(policy_for(ArmId::M4Manual).vault_dir_name())
        .join("events.jsonl");
    let m_raw_evs: Vec<Value> = read_jsonl(&m_ev_path)?;
    let m_flushes: Vec<CycleFlushEvent> = m_raw_evs
        .iter()
        .filter(|v| v["event_type"] == "cycle_flush")
        .map(|v| serde_json::from_value::<CycleFlushEvent>(v.clone()))
        .collect::<Result<_, _>>()?;
    check(
        m_flushes.len() == 2
            && m_flushes[0].variant == CycleFlushVariant::Manual
            && m_flushes[0].cycle_peak_realizable_gain_e8 > 0
            && m_flushes[0].cycle_min_ratio_post24h_bps.is_none()
            && m_flushes[1].variant == CycleFlushVariant::Manual
            && m_flushes[1].cycle_min_realizable_gain_e8 < 0
            && m_flushes[1].cycle_min_ratio_post24h_bps.is_none()
            && m_raw_evs
                .iter()
                .filter(|v| v["event_type"] == "cycle_flush")
                .all(|v| v.get("cycle_min_ratio_post24h_bps").is_none()),
        &format!("M4Manual CycleFlush events mismatch: {m_flushes:?}"),
    )?;
    // Legacy CycleFlushEvent JSON missing the 4 RC-02 fields defaults cleanly to 0/0/0/None
    let mut leg_cf = m_raw_evs
        .iter()
        .find(|v| v["event_type"] == "cycle_flush")
        .cloned()
        .ok_or("missing cycle_flush for legacy check")?;
    if let Some(m) = leg_cf.as_object_mut() {
        for k in [
            "cycle_peak_realizable_gain_e8",
            "cycle_peak_ts_ns",
            "cycle_min_realizable_gain_e8",
            "cycle_min_ratio_post24h_bps",
        ] {
            m.remove(k);
        }
    }
    let dec_leg_cf: CycleFlushEvent = serde_json::from_value(leg_cf)?;
    check(
        dec_leg_cf.cycle_peak_realizable_gain_e8 == 0
            && dec_leg_cf.cycle_peak_ts_ns == 0
            && dec_leg_cf.cycle_min_realizable_gain_e8 == 0
            && dec_leg_cf.cycle_min_ratio_post24h_bps.is_none(),
        &format!("legacy CycleFlushEvent RC-02 defaults failed: {dec_leg_cf:?}"),
    )?;
    check(
        run_m.finish(0)?.global_max_abs_drift_e8 == 0,
        "manual drift != 0",
    )
}

fn build_64p_parity_stream() -> Vec<LiveEvent> {
    let mut evs = vec![
        ev_spec(SEC, ORACLE_SYMBOL, 100_000, 100_000),
        ev_obbo(SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8),
        ev_otrade(SEC + MS, ORACLE_SYMBOL, Side::Long, 50_000 * E8, 10 * E8),
    ];
    let (px, tick) = (100 * E8, 100_000);
    for (idx, sym) in all_v43_tradeable_union().into_iter().enumerate() {
        let dt = SEC + ((idx as i64) + 2) * MS;
        let tk = if sym == "1000PEPEUSDT" { 10_000 } else { tick };
        evs.push(ev_spec(dt, sym, tk, 100_000));
        evs.push(ev_obbo(dt, sym, px, px + tk));
        evs.push(ev_book(dt, sym, px, px + tk, 1_000 * E8, 1_000 * E8));
    }
    let push_open_tp = |out: &mut Vec<LiveEvent>, t0: i64, sym: &str, side: Side| -> i64 {
        let (bq0, bq1, jump, obump) = (1_000 * E8, 5_000 * E8, px / 500, px / 250);
        let (ob_px, bq_b, aq_b, f_side, f_px, tp_px, tp_side) = match side {
            Side::Long => (
                px + obump,
                bq1,
                E8,
                Side::Short,
                px,
                px + (px * 18) / 10_000,
                Side::Long,
            ),
            Side::Short => (
                px - obump,
                E8,
                bq1,
                Side::Long,
                px + tick,
                px - (px * 18) / 10_000,
                Side::Short,
            ),
        };
        out.extend([
            ev_obbo(t0, sym, px, px + tick),
            ev_book(t0, sym, px, px + tick, bq0, bq0),
            ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
            ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
            ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
            ev_obbo(t0 + 5 * SEC + 5 * MS, sym, ob_px, ob_px + tick),
            ev_otrade(t0 + 5 * SEC + 10 * MS, sym, side, ob_px, 500 * E8),
            ev_book(t0 + 5 * SEC + 20 * MS, sym, px, px + tick, bq_b, aq_b),
            ev_trade(t0 + 5 * SEC + 30 * MS, sym, f_side, f_px, bq1 + 500 * E8),
            ev_obbo(t0 + 5 * SEC + 40 * MS, sym, px, px + tick),
            ev_book(t0 + 5 * SEC + 50 * MS, sym, px, px + tick, bq0, bq0),
            ev_book(t0 + 7 * SEC, sym, tp_px - tick, tp_px + tick, bq0, bq0),
            ev_trade(
                t0 + 8 * SEC,
                sym,
                tp_side,
                tp_px + tick * side.sign_f64() as i64,
                10_000 * E8,
            ),
            ev_book(t0 + 9 * SEC, sym, px, px + tick, bq0, bq0),
        ]);
        t0 + 12 * SEC
    };
    let mut t = 10 * SEC;
    t = push_open_tp(&mut evs, t, "DOGEUSDT", Side::Long);
    t = push_open_tp(&mut evs, t, "SOLUSDT", Side::Short);
    t = push_open_tp(&mut evs, t, "LTCUSDT", Side::Long);
    evs.push(ev_obbo(
        t + 65 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
    ));
    evs
}

#[test]
fn test_4_rc02_cycle_extrema_1hz_v2_ratio_reset_and_64p_drift_zero() -> TestResult {
    check_rc02_unit_invariants()?;
    check_rc02_e2e_v2_and_refs()?;
    check_rc02_e2e_target_and_manual()?;

    // Full 16 x 4 = 64 portfolios parity: plain vs vaults vs vaults(no_post_close) vs vaults+live_matrix
    let stream = build_64p_parity_stream();
    let run_mode = |vault_opt: Option<bool>,
                    with_lm: bool|
     -> Result<
        (
            vortex_alfa::application::ablation_runner::AblationSummary,
            Vec<ClosedTradeRecord>,
        ),
        Box<dyn Error>,
    > {
        let dir = TempDirGuard::new("t4_64p_par")?;
        let mut r = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
        if let Some(pc) = vault_opt {
            r.enable_vaults_with_options(&dir.0.join("vault"), pc)?;
        }
        if with_lm {
            r.enable_live_matrix(&dir.0.join("live_matrix.json"), 1)?;
        }
        let mut closed = Vec::new();
        for ev in &stream {
            r.process_event_with(ev, &mut |tr| {
                closed.push(tr.clone());
                Ok(())
            })?;
        }
        let sum = r.finish_with(0, &mut |tr| {
            closed.push(tr.clone());
            Ok(())
        })?;
        Ok((sum, closed))
    };

    let (sum_plain, tr_plain) = run_mode(None, false)?;
    let (sum_vault, tr_vault) = run_mode(Some(true), false)?;
    let (sum_nopc, tr_nopc) = run_mode(Some(false), false)?;
    let (sum_lm, tr_lm) = run_mode(Some(true), true)?;

    check(
        !tr_plain.is_empty() && tr_plain == tr_vault && tr_vault == tr_nopc && tr_nopc == tr_lm,
        "64-portfolio ClosedTradeRecord parity failed across vault/live_matrix modes",
    )?;
    check(
        M_CUM_REF == 344
            && sum_plain.m_cum_ref == 344
            && sum_plain.portfolios.len() == 64
            && sum_plain.global_max_abs_drift_e8 == 0
            && sum_vault.global_max_abs_drift_e8 == 0
            && sum_nopc.global_max_abs_drift_e8 == 0
            && sum_lm.global_max_abs_drift_e8 == 0
            && sum_plain.portfolios == sum_vault.portfolios
            && sum_vault.portfolios == sum_nopc.portfolios
            && sum_nopc.portfolios == sum_lm.portfolios,
        "64-portfolio bit-for-bit parity / M_CUM_REF==344 / zero drift failed",
    )?;

    // Verify all 12 Ref portfolios (3 Ref arms x 4 tiers) stay 0/0/0/None while cycle arms tracked extrema
    let ref_arms = [ArmId::M3Ref, ArmId::M5HeavyRef, ArmId::M4Ref];
    let mut ref_cnt = 0usize;
    let mut cyc_tracked = 0usize;
    for p in &sum_plain.portfolios {
        if ref_arms.contains(&p.arm) {
            ref_cnt += 1;
            check(
                p.cycle_peak_realizable_gain_e8 == 0
                    && p.cycle_peak_ts_ns == 0
                    && p.cycle_min_realizable_gain_e8 == 0
                    && p.cycle_min_ratio_post24h_bps.is_none(),
                &format!(
                    "64p Ref portfolio {:?}/{:?} must remain 0/0/0/None",
                    p.arm, p.tier
                ),
            )?;
        } else if p.cycle_peak_ts_ns > 0 {
            cyc_tracked += 1;
        }
    }
    check(
        ref_cnt == 12 && cyc_tracked == 52,
        &format!("expected 12 Ref & 52 tracked cycle portfolios, got {ref_cnt} / {cyc_tracked}"),
    )?;
    Ok(())
}
