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
use vortex_alfa::application::ablation_bg01_eval::{
    build_bg01_record, Bg01Slot, Bg04CorridorOutcome, FirstHit1020, PostTpFirstHit60sRecord,
};
use vortex_alfa::application::ablation_bg01_tracker::{Bg01ArmTray, Bg01Tracker};
use vortex_alfa::application::ablation_fifo::FifoDualClockEngine;
use vortex_alfa::application::ablation_flight_recorder::{
    FlightRecorder, FlightTrigger, FLIGHT_DEDUP_WINDOW_NS,
};
use vortex_alfa::application::ablation_forensics::{
    ClosedTradeBundle, ClosedTradeForensics, EntryMicroContext, ForensicTracker,
};
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_market_1m_types::{
    Market1mRecord, MarketBar1mSlot, OpenSnap15mRecord,
};
use vortex_alfa::application::ablation_post_abort::{
    canonical_pa01_owner, PostAbort15sRecord, PostAbort15sSlot, PostAbort15sTracker,
    PostAbortReason,
};
use vortex_alfa::application::ablation_pruning::PruneRule;
use vortex_alfa::application::ablation_runner::{AblationRunner, M_CUM_REF};
use vortex_alfa::application::ablation_target_cycle::TargetCycleController;
use vortex_alfa::application::ablation_telemetry::ClosedTradeRecord;
use vortex_alfa::application::ablation_trade_traj::{TradeTrajectory5, TrajTickInput};
use vortex_alfa::application::ablation_vault_types::{
    VaultEventRecord, VaultLatestState, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::policy_for;
use vortex_alfa::domain::arms::universes::{all_v43_tradeable_union, ORACLE_SYMBOL};
use vortex_alfa::domain::cycle_flush::CycleFlushVariant;
use vortex_alfa::domain::signals::ablation_signals::SignalEngine;
use vortex_alfa::domain::signals::ablation_types::{ArmId, CapitalTier, ExitReason, LiveEvent};
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;
const HOUR: i64 = 3_600 * SEC;

const _: () = assert!(size_of::<Bg01Slot>() == 144 && size_of::<Bg01Slot>() <= 160);
const _: () = assert!(size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680);
const _: () = assert!(size_of::<PostAbort15sSlot>() == 64);
const _: () = assert!(size_of::<PostAbort15sTracker>() == 48 * 64);
const _: () = assert!(size_of::<TradeTrajectory5>() == 72 && size_of::<TradeTrajectory5>() <= 72);
const _: () = assert!(size_of::<MarketBar1mSlot>() == 256 && size_of::<MarketBar1mSlot>() <= 256);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v431_{tag}_{}_{seq}", std::process::id()));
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

fn read_jsonl<T: DeserializeOwned>(path: &Path) -> Result<Vec<T>, Box<dyn Error>> {
    if !path.exists() {
        return Ok(Vec::new());
    }
    let raw = fs::read_to_string(path)?;
    raw.lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| Ok(serde_json::from_str::<T>(l)?))
        .collect()
}

fn read_jsonl_values(path: &Path) -> Result<Vec<Value>, Box<dyn Error>> {
    read_jsonl::<Value>(path)
}

fn val_i128(v: &Value, key: &str) -> Result<i128, Box<dyn Error>> {
    let field = v
        .get(key)
        .ok_or_else(|| format!("missing JSON field {key}: {v}"))?;
    if let Some(n) = field.as_i64() {
        return Ok(i128::from(n));
    }
    if let Some(n) = field.as_u64() {
        return Ok(i128::from(n));
    }
    if let Some(s) = field.as_str() {
        return Ok(s.parse::<i128>()?);
    }
    Err(format!("field {key} not i128-compatible: {field}").into())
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
        bid_l5_e8: i128::from(bq).saturating_mul(5),
        ask_l5_e8: i128::from(aq).saturating_mul(5),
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
    open_interest_e8: Option<i128>,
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
        open_interest_e8,
    }
}

fn seed_24_specs_and_books(run: &mut AblationRunner, t0: i64) -> TestResult {
    run.process_event(&ev_spec(t0, ORACLE_SYMBOL, 100_000, 100_000))?;
    run.process_event(&ev_obbo(t0, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_book(
        t0,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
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

fn open_pos_causal(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
    fill_qty: i64,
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
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t0 + 5 * SEC + 5 * MS, sym, ob_bid, ob_ask),
        ev_otrade(t0 + 5 * SEC + 10 * MS, sym, side, otr_px, 500 * E8),
        ev_book(t0 + 5 * SEC + 20 * MS, sym, px, px + tick, bq_book, aq_book),
        ev_trade(
            t0 + 5 * SEC + 30 * MS,
            sym,
            fill_tr_side,
            fill_px,
            bq1 + fill_qty,
        ),
        ev_obbo(t0 + 5 * SEC + 40 * MS, sym, px, px + tick),
        ev_book(t0 + 5 * SEC + 50 * MS, sym, px, px + tick, bq0, bq0),
    ];
    for ev in &seq {
        run.process_event(ev)?;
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
) -> Result<i64, Box<dyn Error>> {
    let mut t = open_pos_causal(run, t0, sym, Side::Long, px, tick, fill_qty)?;
    t += 2 * SEC;
    let tp_px = px + (px * 17) / 10_000;
    run.process_event(&ev_book(
        t,
        sym,
        tp_px - tick,
        tp_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_obbo(t, sym, tp_px, tp_px + tick))?;
    run.process_event(&ev_trade(
        t + 10 * MS,
        sym,
        Side::Long,
        tp_px + tick,
        10_000 * E8,
    ))?;
    t += 20 * MS;
    run.process_event(&ev_obbo(t, sym, px, px + tick))?;
    run.process_event(&ev_book(t, sym, px, px + tick, 1_000 * E8, 1_000 * E8))?;
    Ok(t)
}

fn trigger_resting_long_entry_rtt(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
) -> Result<i64, Box<dyn Error>> {
    let bq0 = 1_000 * E8;
    let bq1 = 5_000 * E8;
    let jump = px / 500; // +20 bps -> sigma ~ 20..30 bps (safe < 72 StormShield & < 120 VolCap)
    let obump = px / 2500; // +4.0 bps -> passes Oracle >= 1.0 bps cleanly
    let seq = [
        ev_obbo(t0, sym, px, px + tick),
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t0 + 5 * SEC, sym, px + obump, px + obump + tick),
        ev_otrade(t0 + 5 * SEC + 5 * MS, sym, Side::Long, px + obump, 500 * E8),
        ev_book(t0 + 5 * SEC + 10 * MS, sym, px, px + tick, bq1, E8),
        // Release in-flight Place after 50ms RTT (placed_ns = t0 + 5s + 65ms)
        ev_book(t0 + 5 * SEC + 65 * MS, sym, px, px + tick, bq1, E8),
        ev_obbo(t0 + 5 * SEC + 70 * MS, sym, px, px + tick),
    ];
    for ev in &seq {
        run.process_event(ev)?;
    }
    Ok(t0 + 5 * SEC + 70 * MS)
}

#[test]
fn test_1_bug01_canonical_open_trade_id_join_out_of_order_fifo() -> TestResult {
    let dir = TempDirGuard::new("t1_bug01_tid")?;
    let cmd_dir = dir.0.join("cmds");
    let tiers = [CapitalTier::tier100(), CapitalTier::tier200()];
    let mut run =
        AblationRunner::with_policies_and_tiers(0.0, 60, vec![policy_for(ArmId::M4Manual)], &tiers);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    // Advance 14 pulses (pulse_seq = 1..=14) so pulse #15 (open_snap_15m) fires right after
    // opening A & B while position A is still < 600s old for fast_dd_500bp.
    let mut t = 65 * SEC;
    for _ in 0..14 {
        run.process_event(&ev_book(
            t,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?;
        t += 60 * SEC;
    }

    // Open position A (SOLUSDT) FIRST, then position B (DOGEUSDT) SECOND on Tier100 & Tier200.
    let px = 100 * E8;
    let tick = 100_000;
    let t_a = open_pos_causal(
        &mut run,
        t - 50 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        tick,
        500 * E8,
    )?;
    let t_b = open_pos_causal(
        &mut run,
        t_a + 5 * SEC,
        "DOGEUSDT",
        Side::Long,
        px,
        tick,
        500 * E8,
    )?;

    // Trigger pulse #15 -> emits open_snap_15m.jsonl while BOTH A and B are open!
    let t_p15 = (t_b + 65 * SEC).max(t + 5 * SEC);
    run.process_event(&ev_book(
        t_p15,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Close B (DOGEUSDT) FIRST via ManualPositionClose with UI trade_id: None (omitted / null).
    // Move DOGEUSDT up +100 bps so net_close_taker >= 0 (covered without reserve).
    let t_close_b = t_p15 + 5 * SEC;
    run.process_event(&ev_book(
        t_close_b,
        "DOGEUSDT",
        101 * E8,
        101 * E8 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    write_cmd_atomic(
        &cmd_dir,
        "cmd_b_t100",
        r#"{"cmd_id":"close-b-100","arm":"M4Manual","tier":"Tier100","action":"ManualPositionClose","symbol":"DOGEUSDT","side":"Long"}"#,
    )?;
    write_cmd_atomic(
        &cmd_dir,
        "cmd_b_t200",
        r#"{"cmd_id":"close-b-200","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"DOGEUSDT","side":"Long","trade_id":null}"#,
    )?;
    run.process_event(&ev_book(
        t_close_b + 2 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Drop A (SOLUSDT) while age < 600s: -550 bps -> fast_dd_500bp, -1000 bps -> near_liq_10pct,
    // -2000 bps -> IsolatedLiquidation!
    let t_dd = t_close_b + 10 * SEC;
    run.process_event(&ev_book(
        t_dd,
        "SOLUSDT",
        94 * E8 + 50_000_000,
        94 * E8 + 50_000_000 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t_dd + 5 * SEC,
        "SOLUSDT",
        90 * E8,
        90 * E8 + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_funding(
        t_dd + 10 * SEC,
        "SOLUSDT",
        0.0,
        80 * E8,
        80 * E8,
        false,
        None,
    ))?;

    let summary = run.finish(0)?;
    check(
        summary.global_max_abs_drift_e8 == 0,
        "test_1 global_max_abs_drift_e8 must be 0",
    )?;

    let vdir = dir.0.join("M4_Manual");
    let snaps: Vec<OpenSnap15mRecord> = read_jsonl(&vdir.join("open_snap_15m.jsonl"))?;
    let trades: Vec<VaultTradeRecord> = read_jsonl(&vdir.join("trades.jsonl"))?;
    let events: Vec<VaultEventRecord> = read_jsonl(&vdir.join("events.jsonl"))?;

    check(
        !snaps.is_empty(),
        "expected at least one open_snap_15m pulse record",
    )?;
    check(
        trades.len() == 4,
        &format!(
            "expected 4 closed trades (2 syms x 2 tiers), got {}",
            trades.len()
        ),
    )?;

    let mut all_tids: BTreeSet<u64> = BTreeSet::new();
    for tr in &trades {
        check(
            tr.trade_id > 0 && all_tids.insert(tr.trade_id),
            &format!("duplicate or zero trade_id in M4_Manual: {tr:?}"),
        )?;
    }

    for &tier in &tiers {
        let mut tier_tids: BTreeSet<u64> = BTreeSet::new();
        let snap_positions: Vec<_> = snaps
            .iter()
            .flat_map(|s| s.positions.iter())
            .filter(|p| p.tier == tier)
            .collect();
        let tid_a = snap_positions
            .iter()
            .find(|p| p.symbol == "SOLUSDT")
            .ok_or("missing SOLUSDT in open_snap_15m")?
            .trade_id;
        let tid_b = snap_positions
            .iter()
            .find(|p| p.symbol == "DOGEUSDT")
            .ok_or("missing DOGEUSDT in open_snap_15m")?
            .trade_id;
        check(
            tid_a > 0 && tid_b > tid_a,
            &format!("{tier:?}: expected tid_b > tid_a > 0, got tid_a={tid_a} tid_b={tid_b}"),
        )?;

        let tier_trades: Vec<(usize, &VaultTradeRecord)> = trades
            .iter()
            .enumerate()
            .filter(|(_, tr)| tr.tier == tier)
            .collect();
        check(
            tier_trades.len() == 2,
            &format!("{tier:?}: expected 2 trades, got {}", tier_trades.len()),
        )?;
        for &(_, tr) in &tier_trades {
            check(
                tier_tids.insert(tr.trade_id),
                "trade_id must be strictly unique per (arm, tier)",
            )?;
        }
        let (idx_b, tr_b) = tier_trades
            .iter()
            .find(|(_, tr)| tr.symbol == "DOGEUSDT")
            .ok_or("missing DOGEUSDT trade")?;
        let (idx_a, tr_a) = tier_trades
            .iter()
            .find(|(_, tr)| tr.symbol == "SOLUSDT")
            .ok_or("missing SOLUSDT trade")?;
        // Out-of-order FIFO verification: B closed BEFORE A even though tid_B > tid_A!
        check(
            idx_b < idx_a
                && tr_b.trade_id == tid_b
                && tr_a.trade_id == tid_a
                && tr_b.trade_id > tr_a.trade_id
                && tr_b.exit_reason == ExitReason::ManualPositionClose
                && tr_a.exit_reason == ExitReason::IsolatedLiquidation,
            &format!(
                "{tier:?}: out-of-order FIFO trade_id join failed: idx_b={idx_b} idx_a={idx_a} tr_b={} tr_a={}",
                tr_b.trade_id, tr_a.trade_id
            ),
        )?;

        // Verify manual_command_ack resolved trade_id == Some(tid_B) despite UI trade_id: None
        let ack_b = events.iter().find_map(|ev| match ev {
            VaultEventRecord::ManualCommandAck(a)
                if a.tier == tier && a.symbol.as_deref() == Some("DOGEUSDT") =>
            {
                Some(a)
            }
            _ => None,
        });
        check(
            ack_b.is_some_and(|a| a.trade_id == Some(tid_b)),
            &format!("{tier:?}: manual_command_ack must resolve trade_id == Some({tid_b}), got {ack_b:?}"),
        )?;

        // Verify 1:1 trade_id join on all 3 flight_blackbox_60s triggers for SOLUSDT
        for trig in [
            FlightTrigger::FastDd500bp,
            FlightTrigger::NearLiq10pct,
            FlightTrigger::IsolatedLiquidation,
        ] {
            let bb = events.iter().find_map(|ev| match ev {
                VaultEventRecord::FlightBlackbox60s(r)
                    if r.tier == tier && r.symbol == "SOLUSDT" && r.trigger == trig =>
                {
                    Some(r)
                }
                _ => None,
            });
            check(
                bb.is_some_and(|r| r.trade_id == tid_a),
                &format!("{tier:?}: flight_blackbox_60s({trig:?}) must carry trade_id={tid_a}, got {bb:?}"),
            )?;
        }

        // Verify 1:1 trade_id join on liquidation event for SOLUSDT
        let liq_tid = events.iter().find_map(|ev| match ev {
            VaultEventRecord::Liquidation {
                tier: t,
                symbol,
                trade_id,
                ..
            } if *t == tier && symbol == "SOLUSDT" => Some(*trade_id),
            _ => None,
        });
        check(
            liq_tid == Some(tid_a),
            &format!("{tier:?}: liquidation event must carry trade_id={tid_a}, got {liq_tid:?}"),
        )?;
    }

    Ok(())
}

#[test]
fn test_2_bug02_bg01b_bug10_exit_qwait_bbo_and_stop10_guard() -> TestResult {
    // Compile-time & runtime layout checks
    check(
        size_of::<Bg01Slot>() == 144
            && size_of::<Bg01Slot>() <= 160
            && size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680,
        "Bg01Slot / Bg01ArmTray size_of contract violated",
    )?;

    // Unit test Bg01Tracker::push_tp_with_qwait: Case A (BUG-10 post-+20 guard) & Case B (-10 before +20)
    let ent = 9_983_000_000_i64; // $99.83
    let ex = 10_000_000_000_i64; // $100.00
    let t0 = 1_000 * SEC;
    let mut trk = Bg01Tracker::new();
    let mut recs: Vec<PostTpFirstHit60sRecord> = Vec::new();

    // Case A: +25 bps FIRST -> then -18 bps inside 60s -> stop10_hit_* MUST remain None!
    trk.push_tp_with_qwait((0, 0), 101, Side::Long, t0, (ent, ex), 16.0, 1234);
    let bid_p25 = ex + 25_000_000; // +25 bps
    let ask_p25 = bid_p25 + 2_000_000; // 2 bps spread
    let bid_m18 = ex - 18_000_000; // -18 bps
    let ask_m18 = bid_m18 + 4_000_000; // ~4 bps spread
    let bid_end = ex + 5_000_000; // +5 bps
    let ask_end = bid_end + 10_000_000; // ~10 bps spread
    let l5 = (50_000 * E8_128, 60_000 * E8_128);

    let feed = |trk: &mut Bg01Tracker,
                recs: &mut Vec<PostTpFirstHit60sRecord>,
                si: usize,
                b: i64,
                a: i64,
                ts: i64|
     -> TestResult {
        let mid = (b + a) / 2;
        trk.on_book_bbo_l5(si, (b, a), mid, l5, ts, |slot, emit_ts, eof| {
            recs.push(build_bg01_record(
                ArmId::M3CycleV2,
                "SOLUSDT",
                slot,
                emit_ts,
                eof,
            ));
            Ok(())
        })?;
        Ok(())
    };

    feed(&mut trk, &mut recs, 0, bid_p25, ask_p25, t0 + 5 * SEC)?;
    feed(&mut trk, &mut recs, 0, bid_m18, ask_m18, t0 + 15 * SEC)?;
    feed(&mut trk, &mut recs, 0, bid_end, ask_end, t0 + 60 * SEC)?;

    check(
        recs.len() == 1,
        &format!(
            "Case A: expected 1 emitted BG-01 record, got {}",
            recs.len()
        ),
    )?;
    let ra = &recs[0];
    let exp_end_sp = 2e4 * (ask_end as f64 - bid_end as f64) / (ask_end as f64 + bid_end as f64);
    check(
        ra.run_10_20_hit == Bg04CorridorOutcome::PlusB
            && ra.first_hit_10_20 == FirstHit1020::Plus20
            && ra.stop10_hit_spread_bps.is_none()
            && ra.stop10_hit_same_l5_e8.is_none()
            && ra.post_mfe_60s_bbo_bps >= 25.0 - 1e-3
            && ra.post_mae_60s_bbo_bps <= -18.0 + 1e-3
            && (f64::from(ra.ret_60s_bbo_bps) - 5.0).abs() < 0.05
            && (f64::from(ra.end_60s_spread_bps) - exp_end_sp).abs() < 0.05
            && ra.exit_queue_wait_ms == 1234
            && ra.mo_5s_bps.is_some()
            && ra.mo_15s_bps.is_some()
            && ra.mo_60s_bps.is_some()
            && ra.post_mfe_60s_bps >= 25.0
            && ra.post_mae_60s_bps <= -15.0,
        &format!("Case A BUG-10/BG-01B invariants failed: {ra:?}"),
    )?;

    // Case B: -15 bps FIRST before +20 bps -> stop10_hit_* MUST be populated!
    recs.clear();
    let t1 = 2_000 * SEC;
    trk.push_tp_with_qwait((0, 1), 102, Side::Long, t1, (ent, ex), 16.0, 567);
    let bid_m15 = ex - 15_000_000;
    let ask_m15 = bid_m15 + 6_000_000;
    feed(&mut trk, &mut recs, 1, bid_m15, ask_m15, t1 + 5 * SEC)?;
    feed(&mut trk, &mut recs, 1, bid_p25, ask_p25, t1 + 15 * SEC)?;
    feed(&mut trk, &mut recs, 1, bid_end, ask_end, t1 + 60 * SEC)?;
    check(
        recs.len() == 1,
        &format!(
            "Case B: expected 1 emitted BG-01 record, got {}",
            recs.len()
        ),
    )?;
    let rb = &recs[0];
    check(
        rb.run_10_20_hit == Bg04CorridorOutcome::MinusA
            && rb.first_hit_10_20 == FirstHit1020::Minus10
            && rb.stop10_hit_spread_bps.is_some_and(|sp| sp > 5.0)
            && rb.stop10_hit_same_l5_e8 == Some(l5.0)
            && rb.exit_queue_wait_ms == 567,
        &format!("Case B -10-first stop10 capture failed: {rb:?}"),
    )?;

    // E2E runner test with maker TP resting > 1s (exit_queue_wait_ms > 0)
    let dir = TempDirGuard::new("t2_bg01_e2e")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![policy_for(ArmId::M3CycleV2)],
        &[CapitalTier::tier100()],
    );
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    let px = 100 * E8;
    let tick = 100_000;
    let t_open = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        px,
        tick,
        500 * E8,
    )?;
    // Wait 1.5s so maker TP rests > 1000ms before filling
    let t_tp = t_open + 1_500 * MS;
    let tp_px = px + (px * 17) / 10_000;
    run.process_event(&ev_book(
        t_tp,
        "SOLUSDT",
        tp_px - tick,
        tp_px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_trade(
        t_tp + 10 * MS,
        "SOLUSDT",
        Side::Long,
        tp_px + tick,
        10_000 * E8,
    ))?;
    // Feed post-TP BBO ticks across 60s window with visible non-zero spread
    run.process_event(&ev_book(
        t_tp + 5 * SEC,
        "SOLUSDT",
        tp_px + 20_000_000,
        tp_px + 25_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t_tp + 15 * SEC,
        "SOLUSDT",
        tp_px - 5_000_000,
        tp_px,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t_tp + 62 * SEC,
        "SOLUSDT",
        tp_px + 8_000_000,
        tp_px + 12_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_2 E2E drift != 0")?;

    let vdir = dir.0.join("M3_CycleV2");
    let trades: Vec<VaultTradeRecord> = read_jsonl(&vdir.join("trades.jsonl"))?;
    let events: Vec<VaultEventRecord> = read_jsonl(&vdir.join("events.jsonl"))?;
    let tp_tr = trades
        .iter()
        .find(|tr| tr.exit_reason == ExitReason::TakeProfitSv)
        .ok_or("missing TakeProfitSv trade in test_2 E2E")?;
    let bg_ev = events
        .iter()
        .find_map(|ev| match ev {
            VaultEventRecord::PostTpFirstHit60s(r) => Some(r),
            _ => None,
        })
        .ok_or("missing post_tp_first_hit_60s event in test_2 E2E")?;
    check(
        tp_tr.exit_queue_wait_ms > 1_000
            && bg_ev.trade_id == tp_tr.trade_id
            && bg_ev.exit_queue_wait_ms == tp_tr.exit_queue_wait_ms
            && !bg_ev.eof_truncated
            && bg_ev.end_60s_spread_bps > 0.0
            && bg_ev.post_mfe_60s_bbo_bps > 0.0
            && bg_ev.post_mae_60s_bbo_bps < 0.0
            && bg_ev.ret_60s_bbo_bps > 0.0,
        &format!(
            "E2E BG-01B / exit_queue_wait_ms mismatch: tr_qwait={} bg_ev={bg_ev:?}",
            tp_tr.exit_queue_wait_ms
        ),
    )?;
    Ok(())
}

#[test]
fn test_3_bug03_bug04_rc01_cycle_motors_and_k0_parity() -> TestResult {
    // Part A: TargetMtmAll (BUG-03 + RC-01 + K = 0)
    {
        let tier = CapitalTier::tier200();
        let w_base = tier.initial_wallet_e8();
        let mut ledger = PortfolioLedger::new(ArmId::M3TargetV3, tier);
        let mut ctrl = TargetCycleController::new(w_base, 100, 10 * SEC);
        let mut fifo = FifoDualClockEngine::new(0.0);
        let mut green_tp = BTreeMap::new();
        let mut taker_sent = BTreeSet::new();
        let sig_eng = SignalEngine::new();
        let mut books: BTreeMap<String, (i64, i64)> = BTreeMap::new();
        let mut closed = Vec::new();

        // Realize prior TP gain on ETHUSDT so w_before > w_base
        ledger.apply_entry_fill("ETHUSDT", Side::Long, 100 * E8, E8, false, 10 * SEC)?;
        let _ = ledger.apply_exit_fill(
            "ETHUSDT",
            100 * E8 + 50_000_000,
            E8,
            false,
            20 * SEC,
            ExitReason::TakeProfitSv,
        )?;
        let w_before = ledger.wallet_e8;
        check(
            w_before > w_base,
            "prior TP gain must increase w_before > w_base",
        )?;

        // Open 1 green (SOLUSDT) + 2 reds (DOGEUSDT, ADAUSDT)
        ledger.apply_entry_fill("SOLUSDT", Side::Long, 100 * E8, E8, false, 30 * SEC)?;
        ledger.apply_entry_fill("DOGEUSDT", Side::Long, 100 * E8, E8, false, 35 * SEC)?;
        ledger.apply_entry_fill("ADAUSDT", Side::Long, 100 * E8, E8, false, 40 * SEC)?;
        let w_before_flush = ledger.wallet_e8;
        check(
            w_before_flush > w_base,
            "w_before_flush must remain > w_base after opening 3 positions",
        )?;

        // SOLUSDT green (+$4.00), DOGEUSDT red (-$0.50), ADAUSDT red (-$0.60) -> E_real >= w_base + $2.00
        books.insert("SOLUSDT".into(), (104 * E8, 104 * E8 + 100_000));
        books.insert(
            "DOGEUSDT".into(),
            (99 * E8 + 50_000_000, 99 * E8 + 50_100_000),
        );
        books.insert(
            "ADAUSDT".into(),
            (99 * E8 + 40_000_000, 99 * E8 + 40_100_000),
        );

        let ev = ctrl
            .step(
                (60 * SEC, 60 * SEC),
                &mut ledger,
                &books,
                &mut fifo,
                &mut green_tp,
                &mut taker_sent,
                &sig_eng,
                |_, rec| {
                    closed.push(rec);
                    Ok(())
                },
            )?
            .ok_or("expected TargetMtmAll flush")?;

        let w_post = ev.op_wallet_after_e8 + ev.vault_transfer_e8;
        let net_post = w_post - w_base;
        check(
            ev.variant == CycleFlushVariant::TargetMtmAll
                && ev.actual_red_cost_e8 > 0
                && ev.reds_closed == 2
                && ev.green_count_at_flush == 1
                && ev.open_count_at_flush == 3
                && ev.taker_fills == 3
                && ev.taker_fee_paid_at_flush_e8 > 0
                && ev.flush_gross_e8 - ev.taker_fee_paid_at_flush_e8 == w_post - w_before_flush
                && ev.cycle_op_gain_e8 == w_before_flush - w_base
                && ev.cycle_start_w_op_e8 == w_base
                && ev.drift_e8 == 0
                && ev.net_post_e8 == net_post
                && ev.vault_transfer_e8 == net_post / 2
                && ev.capital_retained_e8 == net_post - ev.vault_transfer_e8
                && ev.op_wallet_after_e8 == w_post - ev.vault_transfer_e8
                && ev.vault_locked_after_e8 == ev.vault_transfer_e8
                && closed.len() == 3,
            &format!("TargetMtmAll BUG-03/RC-01/K=0 invariant failed: {ev:?}"),
        )?;
    }

    // Part B: ManualCycleFlush (BUG-03 + RC-01) E2E with manual_command_ack.closed_count == 2
    {
        let dir = TempDirGuard::new("t3_manual_flush")?;
        let cmd_dir = dir.0.join("cmds");
        let mut run = AblationRunner::with_policies_and_tiers(
            0.0,
            60,
            vec![policy_for(ArmId::M4Manual)],
            &[CapitalTier::tier200()],
        );
        run.enable_vaults(&dir.0)?;
        run.enable_manual_cmd_dir(&cmd_dir)?;
        seed_24_specs_and_books(&mut run, SEC)?;

        let px = 100 * E8;
        let tick = 100_000;
        let t1 = open_pos_causal(
            &mut run,
            10 * SEC,
            "SOLUSDT",
            Side::Long,
            px,
            tick,
            500 * E8,
        )?;
        let t2 = open_pos_causal(
            &mut run,
            t1 + 5 * SEC,
            "DOGEUSDT",
            Side::Long,
            px,
            tick,
            500 * E8,
        )?;

        // SOLUSDT green (+100 bps), DOGEUSDT red (-30 bps)
        let t_f = t2 + 5 * SEC;
        run.process_event(&ev_book(
            t_f,
            "SOLUSDT",
            101 * E8,
            101 * E8 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_book(
            t_f + MS,
            "DOGEUSDT",
            99 * E8 + 70_000_000,
            99 * E8 + 70_000_000 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;
        write_cmd_atomic(
            &cmd_dir,
            "cmd_flush",
            r#"{"cmd_id":"mflush-1","arm":"M4Manual","tier":"Tier200","action":"ManualCycleFlush"}"#,
        )?;
        run.process_event(&ev_book(
            t_f + 2 * SEC,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?;

        let sum = run.finish(0)?;
        check(
            sum.global_max_abs_drift_e8 == 0,
            "ManualCycleFlush drift != 0",
        )?;

        let evs = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
        let cf_ev = evs
            .iter()
            .find(|e| e["event_type"] == "cycle_flush")
            .ok_or("missing ManualCycleFlush cycle_flush event")?;
        let ack_ev = evs
            .iter()
            .find(|e| e["event_type"] == "manual_command_ack" && e["cmd_id"] == "mflush-1")
            .ok_or("missing ManualCycleFlush manual_command_ack")?;
        check(
            cf_ev["variant"] == "Manual"
                && cf_ev["reds_closed"] == 1
                && cf_ev["green_count_at_flush"] == 1
                && cf_ev["open_count_at_flush"] == 2
                && val_i128(cf_ev, "actual_red_cost_e8")? > 0
                && val_i128(cf_ev, "taker_fee_paid_at_flush_e8")? > 0
                && val_i128(cf_ev, "drift_e8")? == 0
                && ack_ev["closed_count"] == 2,
            &format!("ManualCycleFlush BUG-03/RC-01 mismatch: cf={cf_ev} ack={ack_ev}"),
        )?;
    }

    // Part C: CycleFlushV2 (BUG-04 + RC-01) E2E with 1 mature red + 1 baby red + 1 green
    {
        let dir = TempDirGuard::new("t3_v2_flush")?;
        let tier = CapitalTier::tier200();
        let w0 = tier.initial_wallet_e8();
        let mut run = AblationRunner::with_policies_and_tiers(
            0.0,
            60,
            vec![policy_for(ArmId::M3CycleV2)],
            &[tier],
        );
        run.enable_vaults(&dir.0)?;
        seed_24_specs_and_books(&mut run, SEC)?;

        let px = 100 * E8;
        let tick = 100_000;
        let mut t = 10 * SEC;
        // Accumulate 32 TP wins (~$2.80 > G_min = $2.00 on Tier200)
        for _ in 0..32 {
            t = push_long_tp_win(&mut run, t, "SOLUSDT", px, tick, 500 * E8)?;
            t += 10 * SEC;
        }

        // Open 1 mature red (DOGEUSDT, age > 23h >= 30m, -20 bps -> L_mat/G < 10% theta!)
        let t_mat = open_pos_causal(
            &mut run,
            t + 10 * SEC,
            "DOGEUSDT",
            Side::Long,
            px,
            tick,
            500 * E8,
        )?;
        run.process_event(&ev_book(
            t_mat + 5 * SEC,
            "DOGEUSDT",
            99 * E8 + 80_000_000,
            99 * E8 + 80_000_000 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;

        // Advance to 23h50m: open 1 green (ADAUSDT, +10 bps < +16 bps TP) and 1 baby red (AVAXUSDT, -50 bps, age 6m < 30m)
        let t_23h50 = 23 * HOUR + 50 * MIN;
        let t_grn = open_pos_causal(&mut run, t_23h50, "ADAUSDT", Side::Long, px, tick, 500 * E8)?;
        run.process_event(&ev_book(
            t_grn + 5 * SEC,
            "ADAUSDT",
            100 * E8 + 10_000_000,
            100 * E8 + 10_000_000 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;

        let t_23h55 = 23 * HOUR + 55 * MIN;
        let t_baby = open_pos_causal(
            &mut run,
            t_23h55,
            "AVAXUSDT",
            Side::Long,
            px,
            tick,
            500 * E8,
        )?;
        run.process_event(&ev_book(
            t_baby + 5 * SEC,
            "AVAXUSDT",
            99 * E8 + 50_000_000,
            99 * E8 + 50_000_000 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;

        // Step past 24h01m -> CycleFlushV2 triggers, taker-closes mature red DOGEUSDT, spares baby AVAXUSDT & green ADAUSDT!
        let t_flush = 24 * HOUR + 65 * SEC;
        run.process_event(&ev_book(
            t_flush,
            "DOGEUSDT",
            99 * E8 + 80_000_000,
            99 * E8 + 80_000_000 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_book(
            t_flush + 2 * SEC,
            "DOGEUSDT",
            99 * E8 + 80_000_000,
            99 * E8 + 80_000_000 + tick,
            1_000 * E8,
            1_000 * E8,
        ))?;
        // Emit a pulse after flush so latest_state telemetry reflects next cycle baseline
        run.process_event(&ev_book(
            t_flush + 65 * SEC,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?;

        let sum = run.finish(0)?;
        check(sum.global_max_abs_drift_e8 == 0, "CycleFlushV2 drift != 0")?;

        let evs = read_jsonl_values(&dir.0.join("M3_CycleV2").join("events.jsonl"))?;
        let cf_ev = evs
            .iter()
            .find(|e| e["event_type"] == "cycle_flush" && e["cycle_num"] == 1)
            .ok_or("missing CycleFlushV2 cycle_flush event #1")?;
        let ev_w_base = val_i128(cf_ev, "cycle_start_w_op_e8")?;
        let w_post_sweep = val_i128(cf_ev, "op_wallet_after_e8")?;
        let red_cost = val_i128(cf_ev, "actual_red_cost_e8")?;
        let flush_gross = val_i128(cf_ev, "flush_gross_e8")?;
        let flush_fee = val_i128(cf_ev, "taker_fee_paid_at_flush_e8")?;

        let latest: VaultLatestState =
            serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
        let snap = latest
            .snapshots
            .iter()
            .find(|p| p.arm == ArmId::M3CycleV2 && p.tier == tier)
            .ok_or("missing M3CycleV2 snapshot in latest_state.json")?;
        let cf_tel = snap
            .cycle_flush
            .as_ref()
            .ok_or("missing cycle_flush telemetry on M3CycleV2")?;

        check(
            cf_ev["variant"] == "V2"
                && ev_w_base == w0
                && w_post_sweep > w0
                && cf_tel.cycle_start_w_op_e8 == w_post_sweep
                && cf_tel.cycle_start_w_op_e8 > w0
                && cf_ev["open_count_at_flush"] == 3
                && cf_ev["reds_closed"] == 1
                && cf_ev["babies_spared"] == 1
                && cf_ev["green_count_at_flush"] == 1
                && red_cost > 0
                && flush_fee > 0
                && flush_gross - flush_fee == -red_cost
                && val_i128(cf_ev, "drift_e8")? == 0,
            &format!("CycleFlushV2 BUG-04/RC-01 mismatch: cf_ev={cf_ev} cf_tel={cf_tel:?} w0={w0}"),
        )?;
    }

    Ok(())
}

#[test]
fn test_4_pa01_pa02_bug07_post_abort_15s_counters_and_tier100_filter() -> TestResult {
    // 1. Layout & canonical_pa01_owner disjoint partition across all 23 tradeable symbols
    check(
        size_of::<PostAbort15sSlot>() == 64 && size_of::<PostAbort15sTracker>() == 48 * 64,
        "PostAbort15sSlot / PostAbort15sTracker size_of mismatch",
    )?;
    let (mut c_m3, mut c_m5, mut c_m4) = (0usize, 0usize, 0usize);
    for sym in all_v43_tradeable_union() {
        match canonical_pa01_owner(sym) {
            Some(ArmId::M3CycleV2) => c_m3 += 1,
            Some(ArmId::M5HeavyCycleV2) => c_m5 += 1,
            Some(ArmId::M4FortressV3) => c_m4 += 1,
            other => {
                return Err(format!("unexpected canonical_pa01_owner({sym}) = {other:?}").into());
            }
        }
    }
    check(
        c_m3 == 11
            && c_m5 == 6
            && c_m4 == 6
            && c_m3 + c_m5 + c_m4 == 23
            && canonical_pa01_owner("AAVEUSDT") == Some(ArmId::M5HeavyCycleV2)
            && canonical_pa01_owner("EDENUSDT") == Some(ArmId::M4FortressV3)
            && canonical_pa01_owner("SOLUSDT") == Some(ArmId::M3CycleV2)
            && canonical_pa01_owner(ORACLE_SYMBOL).is_none(),
        &format!("canonical_pa01_owner partition mismatch: m3={c_m3} m5={c_m5} m4={c_m4}"),
    )?;

    // 2. E2E across all 16 arms x 4 tiers
    let dir = TempDirGuard::new("t4_pa01_pa02_bug07")?;
    let mut run = AblationRunner::new(50.0, 60);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    let px = 100 * E8;
    let tick = 100_000;
    let bq0 = 1_000 * E8;

    // (a) OracleToxic queue abort on SOLUSDT (M3CycleV2), AAVEUSDT (M5HeavyCycleV2), EDENUSDT (M4FortressV3)
    //     + 15s counterfactual metrics & 15s gate suppression on SOLUSDT.
    let mut t = 10 * SEC;
    for sym in ["SOLUSDT", "AAVEUSDT", "EDENUSDT"] {
        let t_rest = trigger_resting_long_entry_rtt(&mut run, t, sym, px, tick)?;
        // Trigger OracleToxic: drop OracleBbo sharply below Bybit BBO (u_bps << -0.5)
        let t_ab = t_rest + 100 * MS;
        run.process_event(&ev_obbo(t_ab, sym, px - 50_000_000, px - 50_000_000 + tick))?;
        run.process_event(&ev_otrade(
            t_ab + 5 * MS,
            sym,
            Side::Short,
            px - 50_000_000,
            500 * E8,
        ))?;
        // Release Cancel after 50ms RTT
        run.process_event(&ev_book(t_ab + 80 * MS, sym, px, px + tick, bq0, bq0))?;
        run.process_event(&ev_obbo(t_ab + 90 * MS, sym, px, px + tick))?;

        if sym == "SOLUSDT" {
            // +2s: trade at limit_px_e8 (Short hits Long bid) -> would_fill_ms == 2000
            run.process_event(&ev_trade(t_ab + 2 * SEC, sym, Side::Short, px, 10 * E8))?;
            // +3s: attempt a SECOND OracleToxic abort inside the 15s gate -> MUST be suppressed!
            let t_rest2 =
                trigger_resting_long_entry_rtt(&mut run, t_ab + 2_500 * MS, sym, px, tick)?;
            let t_ab2 = t_rest2 + 100 * MS; // ~7.7s after t_ab (< 15s!)
            run.process_event(&ev_obbo(
                t_ab2,
                sym,
                px - 50_000_000,
                px - 50_000_000 + tick,
            ))?;
            run.process_event(&ev_otrade(
                t_ab2 + 5 * MS,
                sym,
                Side::Short,
                px - 50_000_000,
                500 * E8,
            ))?;
            run.process_event(&ev_book(t_ab2 + 80 * MS, sym, px, px + tick, bq0, bq0))?;
            run.process_event(&ev_obbo(t_ab2 + 90 * MS, sym, px, px + tick))?;
            // +9s: BBO bid +8 bps (covers mo_5s_bbo_bps if not yet taken, sets mfe >= +8 bps)
            run.process_event(&ev_book(
                t_ab + 9 * SEC,
                sym,
                px + 8_000_000,
                px + 8_000_000 + tick,
                bq0,
                bq0,
            ))?;
            // +11s: BBO bid -6 bps (sets mae <= -6 bps)
            run.process_event(&ev_book(
                t_ab + 11 * SEC,
                sym,
                px - 6_000_000,
                px - 6_000_000 + tick,
                bq0,
                bq0,
            ))?;
            // +15s: BBO bid +4 bps (closes 15s window, sets mo_15s_bbo_bps)
            run.process_event(&ev_book(
                t_ab + 15 * SEC,
                sym,
                px + 4_000_000,
                px + 4_000_000 + tick,
                bq0,
                bq0,
            ))?;
            run.process_event(&ev_book(t_ab + 16 * SEC, sym, px, px + tick, bq0, bq0))?;
            run.process_event(&ev_obbo(t_ab + 16 * SEC, sym, px, px + tick))?;
        } else {
            run.process_event(&ev_book(
                t_ab + 5 * SEC,
                sym,
                px + 5_000_000,
                px + 5_000_000 + tick,
                bq0,
                bq0,
            ))?;
            run.process_event(&ev_book(
                t_ab + 15 * SEC,
                sym,
                px - 3_000_000,
                px - 3_000_000 + tick,
                bq0,
                bq0,
            ))?;
            run.process_event(&ev_book(t_ab + 16 * SEC, sym, px, px + tick, bq0, bq0))?;
            run.process_event(&ev_obbo(t_ab + 16 * SEC, sym, px, px + tick))?;
        }
        t = t_ab + 25 * SEC;
    }

    // (b) StaleBehindBbo cancel (>= 2s) on SOLUSDT -> PA-02 stale_entry_cancels_count > 0
    let t_stale_rest = trigger_resting_long_entry_rtt(&mut run, t, "SOLUSDT", px, tick)?;
    let t_stale = t_stale_rest + 2_200 * MS;
    run.process_event(&ev_obbo(
        t_stale,
        "SOLUSDT",
        px + 20_000_000,
        px + 20_000_000 + tick,
    ))?;
    run.process_event(&ev_book(
        t_stale,
        "SOLUSDT",
        px + 20_000_000,
        px + 20_000_000 + tick,
        bq0,
        bq0,
    ))?;
    run.process_event(&ev_obbo(t_stale + 16 * SEC, "SOLUSDT", px, px + tick))?;
    run.process_event(&ev_book(
        t_stale + 16 * SEC,
        "SOLUSDT",
        px,
        px + tick,
        bq0,
        bq0,
    ))?;

    // (c) post_only reject (b_cross) on SOLUSDT -> PA-02 post_only_rejects_count > 0
    // Submit Long entry at limit=px (in-flight 50ms RTT), then drop Bybit ask <= px at +15ms before RTT!
    let t_po = t_stale + 25 * SEC;
    let jump = px / 500;
    let obump = px / 250;
    run.process_event(&ev_obbo(t_po, "SOLUSDT", px, px + tick))?;
    run.process_event(&ev_book(t_po, "SOLUSDT", px, px + tick, bq0, bq0))?;
    run.process_event(&ev_book(
        t_po + SEC,
        "SOLUSDT",
        px + jump,
        px + jump + tick,
        bq0,
        bq0,
    ))?;
    run.process_event(&ev_book(t_po + 2 * SEC, "SOLUSDT", px, px + tick, bq0, bq0))?;
    run.process_event(&ev_obbo(t_po + 2 * SEC, "SOLUSDT", px, px + tick))?;
    run.process_event(&ev_obbo(
        t_po + 5 * SEC,
        "SOLUSDT",
        px + obump,
        px + obump + tick,
    ))?;
    run.process_event(&ev_otrade(
        t_po + 5 * SEC + 5 * MS,
        "SOLUSDT",
        Side::Long,
        px + obump,
        500 * E8,
    ))?;
    // Entry order Place(Long, limit=px, post_only=true) submitted here at t_po + 5s + 10ms (arrives +60ms)
    run.process_event(&ev_book(
        t_po + 5 * SEC + 10 * MS,
        "SOLUSDT",
        px,
        px + tick,
        5_000 * E8,
        E8,
    ))?;
    // Drop book BEFORE 50ms RTT so ask = px - tick <= limit_px -> b_cross rejects post_only!
    run.process_event(&ev_book(
        t_po + 5 * SEC + 25 * MS,
        "SOLUSDT",
        px - 2 * tick,
        px - tick,
        bq0,
        bq0,
    ))?;
    // Advance past 50ms RTT so in-flight Place executes and hits post_only reject
    run.process_event(&ev_book(
        t_po + 5 * SEC + 75 * MS,
        "SOLUSDT",
        px - 2 * tick,
        px - tick,
        bq0,
        bq0,
    ))?;

    // Emit pulse to materialize latest_state.json with PA-02 counters
    run.process_event(&ev_book(
        t_po + 70 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        bq0,
        bq0,
    ))?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_4 drift != 0")?;

    // Inspect events.jsonl across ALL 16 arms
    let sa: VaultSummaryAll =
        serde_json::from_str(&fs::read_to_string(dir.0.join("summary_all.json"))?)?;
    check(
        sa.arm_vaults.len() == 16,
        &format!(
            "expected 16 arm vaults in summary_all.json, got {}",
            sa.arm_vaults.len()
        ),
    )?;
    let mut pa01_by_arm: BTreeMap<ArmId, Vec<PostAbort15sRecord>> = BTreeMap::new();
    let mut total_qa_events = 0usize;
    for av in &sa.arm_vaults {
        let arm_id = av.arm;
        let ev_path = dir.0.join(&av.vault_dir).join("events.jsonl");
        let evs: Vec<VaultEventRecord> = read_jsonl(&ev_path)?;
        for ev in evs {
            match ev {
                VaultEventRecord::PostAbort15s(r) => {
                    check(
                        r.tier == CapitalTier::tier100() && r.arm == arm_id,
                        &format!("post_abort_15s must be Tier100 and match arm: {r:?}"),
                    )?;
                    pa01_by_arm.entry(arm_id).or_default().push(r);
                }
                VaultEventRecord::QueueAbort { tier, .. } => {
                    total_qa_events += 1;
                    check(
                        tier == CapitalTier::tier100(),
                        &format!("BUG-07: queue_abort in events.jsonl must be Tier100 only, got {tier:?} on {arm_id:?}"),
                    )?;
                }
                _ => {}
            }
        }
    }

    // Verify zero duplication & exact canonical owner routing
    check(
        pa01_by_arm.len() == 3
            && pa01_by_arm.contains_key(&ArmId::M3CycleV2)
            && pa01_by_arm.contains_key(&ArmId::M5HeavyCycleV2)
            && pa01_by_arm.contains_key(&ArmId::M4FortressV3),
        &format!(
            "post_abort_15s must emit ONLY on the 3 canonical owner arms, got keys={:?}",
            pa01_by_arm.keys().collect::<Vec<_>>()
        ),
    )?;
    let sol_recs = pa01_by_arm
        .get(&ArmId::M3CycleV2)
        .ok_or("missing M3CycleV2 post_abort_15s")?;
    let aave_recs = pa01_by_arm
        .get(&ArmId::M5HeavyCycleV2)
        .ok_or("missing M5HeavyCycleV2 post_abort_15s")?;
    let eden_recs = pa01_by_arm
        .get(&ArmId::M4FortressV3)
        .ok_or("missing M4FortressV3 post_abort_15s")?;

    check(
        sol_recs.iter().all(|r| r.symbol == "SOLUSDT")
            && aave_recs.iter().all(|r| r.symbol == "AAVEUSDT")
            && eden_recs.iter().all(|r| r.symbol == "EDENUSDT")
            && aave_recs.len() == 1
            && eden_recs.len() == 1,
        &format!(
            "canonical owner routing mismatch: sol={sol_recs:?} aave={aave_recs:?} eden={eden_recs:?}"
        ),
    )?;

    // SOLUSDT: exactly 1 OracleToxic (2nd suppressed by 15s gate!) and 1 StaleBehindBbo
    let sol_toxic: Vec<_> = sol_recs
        .iter()
        .filter(|r| r.reason == PostAbortReason::OracleToxic)
        .collect();
    let sol_stale: Vec<_> = sol_recs
        .iter()
        .filter(|r| r.reason == PostAbortReason::StaleBehindBbo)
        .collect();
    check(
        sol_toxic.len() == 1 && sol_stale.len() == 1,
        &format!(
            "expected 1 OracleToxic (15s gate suppressed 2nd) + 1 StaleBehindBbo on SOLUSDT, got toxic={} stale={}",
            sol_toxic.len(),
            sol_stale.len()
        ),
    )?;
    let st0 = sol_toxic[0];
    check(
        !st0.eof_truncated
            && st0.would_fill_ms == Some(2_000)
            && st0.mo_5s_bbo_bps.is_some()
            && st0.mo_15s_bbo_bps.is_some()
            && st0.mfe_15s_bbo_bps >= 7.5
            && st0.mae_15s_bbo_bps <= -5.5
            && st0.done_mask == 7,
        &format!("SOLUSDT OracleToxic post_abort_15s counterfactual metrics mismatch: {st0:?}"),
    )?;

    // PA-02 & BUG-07 verification in latest_state.json and summary
    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let m3_snaps: Vec<_> = latest
        .snapshots
        .iter()
        .filter(|p| p.arm == ArmId::M3CycleV2)
        .map(|p| {
            (
                p.tier,
                p.stale_entry_cancels_count,
                p.post_only_rejects_count,
                p.queue_aborts_count,
            )
        })
        .collect();
    check(
        latest
            .snapshots
            .iter()
            .any(|p| p.arm == ArmId::M3CycleV2 && p.stale_entry_cancels_count > 0)
            && latest
                .snapshots
                .iter()
                .any(|p| p.arm == ArmId::M3CycleV2 && p.post_only_rejects_count > 0),
        &format!(
            "PA-02 counters stale_entry_cancels_count & post_only_rejects_count must be > 0 in latest_state.json; m3={m3_snaps:?}"
        ),
    )?;
    check(
        total_qa_events > 0,
        "expected non-zero Tier100 queue_abort events in events.jsonl",
    )?;
    for tier in [
        CapitalTier::tier200(),
        CapitalTier::tier1000(),
        CapitalTier::tier2000(),
    ] {
        let qa_cnt = sum
            .portfolios
            .iter()
            .find(|p| p.arm == ArmId::M3CycleV2 && p.tier == tier)
            .ok_or("missing M3CycleV2 tier snapshot")?
            .queue_aborts_count;
        check(
            qa_cnt > 0,
            &format!(
                "BUG-07: {tier:?} snapshot must still increment queue_aborts_count, got {qa_cnt}"
            ),
        )?;
    }

    Ok(())
}

#[test]
fn test_5_bz01_bz02_bug06_bug08_bug09_trajectory_forensics_bc01_and_flight_dedup() -> TestResult {
    // 1. TradeTrajectory5 layout, BZ-01, and BZ-02 + skip_serializing_if on VaultTradeRecord
    check(
        size_of::<TradeTrajectory5>() == 72 && size_of::<TradeTrajectory5>() <= 72,
        "TradeTrajectory5 must be exactly 72 bytes",
    )?;

    let epx = 100 * E8;
    let t0 = 1_000 * SEC;
    let mut traj = TradeTrajectory5::new();
    // BZ-01: -100 bps -> rebound -20 bps -> deeper -250 bps (resets to None!) -> rebound -120 bps
    traj.on_ladder_tick(t0 + 10 * SEC, t0, Side::Long, epx, 99 * E8);
    check(
        traj.best_upnl_after_max_mae_bps().is_none(),
        "at initial max MAE tick, best_upnl_after_max_mae_bps must be None",
    )?;
    traj.on_ladder_tick(t0 + 20 * SEC, t0, Side::Long, epx, 99 * E8 + 80_000_000);
    check(
        traj.best_upnl_after_max_mae_bps() == Some(-20),
        &format!(
            "BZ-01 rebound to -20 bps mismatch: {:?}",
            traj.best_upnl_after_max_mae_bps()
        ),
    )?;
    traj.on_ladder_tick(t0 + 30 * SEC, t0, Side::Long, epx, 97 * E8 + 50_000_000);
    check(
        traj.best_upnl_after_max_mae_bps().is_none(),
        &format!(
            "BZ-01 deeper MAE (-250 bps) MUST reset best_upnl_after_max_mae_bps to None, got {:?}",
            traj.best_upnl_after_max_mae_bps()
        ),
    )?;
    traj.on_ladder_tick(t0 + 40 * SEC, t0, Side::Long, epx, 98 * E8 + 80_000_000);
    check(
        traj.best_upnl_after_max_mae_bps() == Some(-120),
        &format!(
            "BZ-01 rebound to -120 bps mismatch: {:?}",
            traj.best_upnl_after_max_mae_bps()
        ),
    )?;

    // BZ-02: ticks < 8h leave best_bbo_after_8h_bps=None & be_near_miss_cnt=0, omitted from JSON
    let mk_tick = |ts_ns: i64, mark_px_e8: i64| TrajTickInput {
        ts_ns,
        entry_ts_ns: t0,
        side: Side::Long,
        entry_px_e8: epx,
        mark_px_e8,
        qty_e8: E8,
        total_filled_qty_e8: E8,
        target_notional_e8: 100 * E8_128,
        open_fee_e8: 0,
        open_fund_e8: 0,
        mae_abs_bps: 250.0,
    };
    traj.on_book_tick(&mk_tick(t0 + 7 * HOUR + 59 * MIN, 99 * E8 + 95_000_000)); // -5 bps < 8h
    check(
        traj.best_bbo_after_8h_bps().is_none() && traj.be_near_miss_cnt() == 0,
        "BZ-02 ticks < 8h must not populate best_bbo_after_8h_bps or be_near_miss_cnt",
    )?;

    let make_vault_trade =
        |best_max_mae: Option<i32>, best_8h: Option<i32>, nm: u16| -> VaultTradeRecord {
            let bundle = ClosedTradeBundle {
                record: ClosedTradeRecord {
                    ts_ns: t0 + 9 * HOUR,
                    arm: ArmId::M3CycleV2,
                    tier: CapitalTier::tier100(),
                    symbol: "SOLUSDT".into(),
                    side: Side::Long,
                    qty_e8: E8,
                    entry_px_e8: epx,
                    exit_px_e8: epx,
                    last_exit_px_e8: i128::from(epx),
                    gross_e8: 0,
                    fees_e8: 0,
                    funding_e8: 0,
                    net_e8: 0,
                    net_bps: 0.0,
                    hold_secs: 0.0,
                    exit_reason: ExitReason::EndOfStreamMtm,
                    wallet_after_e8: 100 * E8_128,
                    drift_e8: 0,
                    reached_non_stub_ts_ns: None,
                    fr_at_30m_bps: None,
                    upnl_at_30m_bps: None,
                    first_be_touch_ts_ns: None,
                    open_slots_same_side_at_entry: 0,
                    sec_to_mae_200_bp: None,
                    sec_to_mae_500_bp: None,
                    sec_to_mae_945_bp: None,
                    sec_to_mae_1500_bp: None,
                    best_recovery_after_500bp_bps: None,
                    entry_snap: Default::default(),
                    queue_realism: Default::default(),
                    vetoes_caused_while_open: 0,
                    age_at_max_mae_s: None,
                    best_upnl_after_200bp_bps: None,
                    best_upnl_after_max_mae_bps: best_max_mae,
                    best_bbo_after_8h_bps: best_8h,
                    be_near_miss_cnt: nm,
                    exit_snap: Default::default(),
                    tp_diag: Default::default(),
                    exit_queue_wait_ms: 0,
                },
                forensics: ClosedTradeForensics {
                    close_ts_ns: t0 + 9 * HOUR,
                    micro: EntryMicroContext::default(),
                    ..Default::default()
                },
                treasury: None,
                prune_rule: PruneRule::None,
                vault_locked_e8: 0,
                compound_e8: 0,
                effective_clip_e8: CapitalTier::tier100().target_clip_e8(),
                open_trade_id: 1,
            };
            VaultTradeRecord::from_bundle("run_test".into(), 1, &bundle)
        };

    let json_pre8h = serde_json::to_string(&make_vault_trade(
        traj.best_upnl_after_max_mae_bps(),
        traj.best_bbo_after_8h_bps(),
        traj.be_near_miss_cnt(),
    ))?;
    check(
        !json_pre8h.contains("best_bbo_after_8h_bps") && !json_pre8h.contains("be_near_miss_cnt"),
        &format!("skip_serializing_if failed for pre-8h trade JSON: {json_pre8h}"),
    )?;

    // At >= 8h: -5 bps (cnt=1) -> -11 bps -> -6 bps (hysteresis keeps cnt=1!) -> -20 bps -> -4 bps (cnt=2!) -> +10 bps
    traj.on_book_tick(&mk_tick(t0 + 8 * HOUR, 99 * E8 + 95_000_000)); // -5 bps -> cnt=1
    check(
        traj.be_near_miss_cnt() == 1,
        "expected be_near_miss_cnt == 1 at -5 bps",
    )?;
    traj.on_book_tick(&mk_tick(t0 + 8 * HOUR + SEC, 99 * E8 + 89_000_000)); // -11 bps (> -15, still armed)
    traj.on_book_tick(&mk_tick(t0 + 8 * HOUR + 2 * SEC, 99 * E8 + 94_000_000)); // -6 bps -> hysteresis keeps 1!
    check(
        traj.be_near_miss_cnt() == 1,
        &format!(
            "hysteresis must keep count=1 after -11->-6 bps, got {}",
            traj.be_near_miss_cnt()
        ),
    )?;
    traj.on_book_tick(&mk_tick(t0 + 8 * HOUR + 3 * SEC, 99 * E8 + 80_000_000)); // -20 bps (<= -15, re-arms!)
    traj.on_book_tick(&mk_tick(t0 + 8 * HOUR + 4 * SEC, 99 * E8 + 96_000_000)); // -4 bps -> cnt=2!
    traj.on_book_tick(&mk_tick(t0 + 8 * HOUR + 5 * SEC, 100 * E8 + 10_000_000)); // +10 bps
    check(
        traj.be_near_miss_cnt() == 2 && traj.best_bbo_after_8h_bps() == Some(10),
        &format!(
            "BZ-02 post-8h mismatch: cnt={} best={:?}",
            traj.be_near_miss_cnt(),
            traj.best_bbo_after_8h_bps()
        ),
    )?;
    let json_post8h = serde_json::to_string(&make_vault_trade(
        traj.best_upnl_after_max_mae_bps(),
        traj.best_bbo_after_8h_bps(),
        traj.be_near_miss_cnt(),
    ))?;
    check(
        json_post8h.contains("\"best_bbo_after_8h_bps\":10")
            && json_post8h.contains("\"be_near_miss_cnt\":2"),
        &format!("post-8h JSON must include BZ-02 keys: {json_post8h}"),
    )?;

    // 2. BUG-06: ForensicTracker::on_tp_placed preserves FIRST t1 on subsequent t2 > t1
    let mut ft = ForensicTracker::default();
    ft.record_entry_sent("SOLUSDT", t0, 100 * E8_128, EntryMicroContext::default());
    ft.on_entry_fill("SOLUSDT", t0 + 10 * MS, true, 77);
    let t1 = t0 + 20 * MS;
    let t2 = t0 + 5_000 * MS;
    ft.on_tp_placed("SOLUSDT", t1);
    ft.on_tp_placed("SOLUSDT", t2);
    let close_ts = t0 + 10_000 * MS;
    let mut ledger = PortfolioLedger::new(ArmId::M3CycleV2, CapitalTier::tier100());
    ledger.apply_entry_fill("SOLUSDT", Side::Long, epx, E8, false, t0 + 10 * MS)?;
    let lc = ledger
        .apply_exit_fill(
            "SOLUSDT",
            epx + 17_000_000,
            E8,
            false,
            close_ts,
            ExitReason::TakeProfitSv,
        )?
        .ok_or("expected LedgerClose")?;
    let b = ft.finalize_close(&lc, None, PruneRule::None);
    check(
        b.open_trade_id == 77
            && b.forensics.tp_placed_ts_ns == Some(t1)
            && b.forensics.dual_clock_gap_ns == close_ts - t1
            && b.forensics.dual_clock_gap_ns > 0,
        &format!("BUG-06 first tp_placed_ts_ns mismatch: {:?}", b.forensics),
    )?;

    // 3. BUG-08: BC-01 (vetoes_caused_while_open) excludes imbalance_penalty & VolCap (>120),
    //    and increments on genuine SideCap matching slot_veto_signal!
    {
        let dir = TempDirGuard::new("t5_bug08_bc01")?;
        let mut run = AblationRunner::with_policies_and_tiers(
            0.0,
            60,
            vec![policy_for(ArmId::M3CycleV2)],
            &[CapitalTier::tier2000()],
        );
        run.enable_vaults(&dir.0)?;
        seed_24_specs_and_books(&mut run, SEC)?;

        let px = 100 * E8;
        let tick = 100_000;
        let bq0 = 1_000 * E8;
        let mut t = 10 * SEC;

        // Open 3 Longs (nl=3, ns=0, imbalance=3)
        for sym in ["SOLUSDT", "SUIUSDT", "AVAXUSDT"] {
            t = open_pos_causal(&mut run, t, sym, Side::Long, px, tick, 5_000 * E8)?;
            t += 6 * SEC;
        }
        // Trigger imbalance_penalty veto on LINKUSDT: score_3f ~ 0.525 in [0.48, 0.576)
        let obump = px / 250;
        run.process_event(&ev_obbo(t, "LINKUSDT", px, px + tick))?;
        run.process_event(&ev_book(t, "LINKUSDT", px, px + tick, bq0, bq0))?;
        run.process_event(&ev_book(
            t + SEC,
            "LINKUSDT",
            px + px / 500,
            px + px / 500 + tick,
            bq0,
            bq0,
        ))?;
        run.process_event(&ev_book(t + 2 * SEC, "LINKUSDT", px, px + tick, bq0, bq0))?;
        run.process_event(&ev_obbo(t + 2 * SEC, "LINKUSDT", px, px + tick))?;
        // Wait 3s so 2s OFI window is fresh; bq=3000 vs aq=1000 => l2_geom=0.50, ofi_l1=1.0, tfi=0 => score_3f=0.525
        let t_imb = t + 5 * SEC;
        run.process_event(&ev_obbo(t_imb, "LINKUSDT", px + obump, px + obump + tick))?;
        run.process_event(&ev_otrade(
            t_imb + 5 * MS,
            "LINKUSDT",
            Side::Long,
            px + obump,
            500 * E8,
        ))?;
        run.process_event(&ev_book(
            t_imb + 10 * MS,
            "LINKUSDT",
            px,
            px + tick,
            3_000 * E8,
            bq0,
        ))?;
        run.process_event(&ev_obbo(t_imb + 20 * MS, "LINKUSDT", px, px + tick))?;
        run.process_event(&ev_book(
            t_imb + 25 * MS,
            "LINKUSDT",
            px,
            px + tick,
            bq0,
            bq0,
        ))?;

        // Open 1 Short (DOGEUSDT) + 2 more Longs (LINKUSDT, NEARUSDT) -> nl=5, ns=1 (at SideCap!)
        t = open_pos_causal(
            &mut run,
            t_imb + 6 * SEC,
            "DOGEUSDT",
            Side::Short,
            px,
            tick,
            5_000 * E8,
        )?;
        t = open_pos_causal(
            &mut run,
            t + 6 * SEC,
            "LINKUSDT",
            Side::Long,
            px,
            tick,
            5_000 * E8,
        )?;
        t = open_pos_causal(
            &mut run,
            t + 6 * SEC,
            "NEARUSDT",
            Side::Long,
            px,
            tick,
            5_000 * E8,
        )?;

        // Fire VolCap (>120 bps sigma) Long signal on XRPUSDT while nl=5 -> MUST NOT increment BC-01!
        let t_vc = t + 6 * SEC;
        let big_jump = (px * 250) / 10_000; // +250 bps -> sigma_60s >> 120 bps
        run.process_event(&ev_obbo(t_vc, "XRPUSDT", px, px + tick))?;
        run.process_event(&ev_book(t_vc, "XRPUSDT", px, px + tick, bq0, bq0))?;
        run.process_event(&ev_book(
            t_vc + SEC,
            "XRPUSDT",
            px + big_jump,
            px + big_jump + tick,
            bq0,
            bq0,
        ))?;
        run.process_event(&ev_book(t_vc + 2 * SEC, "XRPUSDT", px, px + tick, bq0, bq0))?;
        run.process_event(&ev_obbo(t_vc + 2 * SEC, "XRPUSDT", px, px + tick))?;
        run.process_event(&ev_obbo(
            t_vc + 5 * SEC,
            "XRPUSDT",
            px + obump,
            px + obump + tick,
        ))?;
        run.process_event(&ev_otrade(
            t_vc + 5 * SEC + 5 * MS,
            "XRPUSDT",
            Side::Long,
            px + obump,
            500 * E8,
        ))?;
        run.process_event(&ev_book(
            t_vc + 5 * SEC + 10 * MS,
            "XRPUSDT",
            px,
            px + tick,
            10_000 * E8,
            E8,
        ))?;
        run.process_event(&ev_obbo(t_vc + 5 * SEC + 20 * MS, "XRPUSDT", px, px + tick))?;
        run.process_event(&ev_book(
            t_vc + 5 * SEC + 25 * MS,
            "XRPUSDT",
            px,
            px + tick,
            bq0,
            bq0,
        ))?;

        // Fire genuine SideCap Long signal on ADAUSDT with normal sigma (~25 bps <= 120) -> BC-01 MUST increment ONCE!
        let t_sc = t_vc + 12 * SEC;
        run.process_event(&ev_obbo(t_sc, "ADAUSDT", px, px + tick))?;
        run.process_event(&ev_book(t_sc, "ADAUSDT", px, px + tick, bq0, bq0))?;
        run.process_event(&ev_book(
            t_sc + SEC,
            "ADAUSDT",
            px + px / 500,
            px + px / 500 + tick,
            bq0,
            bq0,
        ))?;
        run.process_event(&ev_book(t_sc + 2 * SEC, "ADAUSDT", px, px + tick, bq0, bq0))?;
        run.process_event(&ev_obbo(t_sc + 2 * SEC, "ADAUSDT", px, px + tick))?;
        run.process_event(&ev_obbo(
            t_sc + 5 * SEC,
            "ADAUSDT",
            px + obump,
            px + obump + tick,
        ))?;
        run.process_event(&ev_otrade(
            t_sc + 5 * SEC + 5 * MS,
            "ADAUSDT",
            Side::Long,
            px + obump,
            500 * E8,
        ))?;
        run.process_event(&ev_book(
            t_sc + 5 * SEC + 10 * MS,
            "ADAUSDT",
            px,
            px + tick,
            10_000 * E8,
            E8,
        ))?;
        run.process_event(&ev_obbo(t_sc + 5 * SEC + 20 * MS, "ADAUSDT", px, px + tick))?;
        run.process_event(&ev_book(
            t_sc + 5 * SEC + 25 * MS,
            "ADAUSDT",
            px,
            px + tick,
            bq0,
            bq0,
        ))?;

        let sum = run.finish(0)?;
        check(sum.global_max_abs_drift_e8 == 0, "BUG-08 drift != 0")?;
        let snap = &sum.portfolios[0];
        check(
            snap.veto_breakdown.imbalance_penalty >= 1,
            &format!(
                "expected imbalance_penalty >= 1, got {:?}",
                snap.veto_breakdown
            ),
        )?;

        let vdir = dir.0.join("M3_CycleV2");
        let trades: Vec<VaultTradeRecord> = read_jsonl(&vdir.join("trades.jsonl"))?;
        let evs: Vec<VaultEventRecord> = read_jsonl(&vdir.join("events.jsonl"))?;
        let slot_vetos: Vec<_> = evs
            .iter()
            .filter(|e| matches!(e, VaultEventRecord::SlotVetoSignal { .. }))
            .collect();
        check(
            slot_vetos.len() == 1,
            &format!(
                "expected exactly 1 genuine slot_veto_signal (ADAUSDT SideCap), got {slot_vetos:?}"
            ),
        )?;
        for sym in ["SOLUSDT", "SUIUSDT", "AVAXUSDT", "LINKUSDT", "NEARUSDT"] {
            let tr = trades
                .iter()
                .find(|tr| tr.symbol == sym)
                .ok_or("missing Long trade")?;
            check(
                tr.vetoes_caused_while_open == 1,
                &format!(
                    "BUG-08: {sym} Long must have vetoes_caused_while_open == 1 (only genuine SideCap, excluding imbalance_penalty & VolCap), got {}",
                    tr.vetoes_caused_while_open
                ),
            )?;
        }
        let doge_tr = trades
            .iter()
            .find(|tr| tr.symbol == "DOGEUSDT")
            .ok_or("missing DOGEUSDT Short trade")?;
        check(
            doge_tr.vetoes_caused_while_open == 0,
            &format!(
                "DOGEUSDT Short must have 0 side-cap vetoes, got {}",
                doge_tr.vetoes_caused_while_open
            ),
        )?;
    }

    // 4. BUG-09: wide-spread BBO exit_px triggers fast_dd_500bp even when mid is -400 bps,
    //    AND FlightRecorder::should_emit_tier allows back-to-back IsolatedLiquidation < 300s!
    {
        let dir = TempDirGuard::new("t5_bug09_fastdd")?;
        let mut run = AblationRunner::with_policies_and_tiers(
            0.0,
            60,
            vec![policy_for(ArmId::M3CycleV2)],
            &[CapitalTier::tier100()],
        );
        run.enable_vaults(&dir.0)?;
        seed_24_specs_and_books(&mut run, SEC)?;

        let px = 100 * E8;
        let tick = 100_000;
        let t_open = open_pos_causal(
            &mut run,
            10 * SEC,
            "SOLUSDT",
            Side::Long,
            px,
            tick,
            500 * E8,
        )?;
        // Wide spread: bid = $94.50 (-550 bps), ask = $97.50 -> mid = $96.00 (-400 bps!)
        run.process_event(&ev_book(
            t_open + 30 * SEC,
            "SOLUSDT",
            94 * E8 + 50_000_000,
            97 * E8 + 50_000_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        let sum = run.finish(0)?;
        check(sum.global_max_abs_drift_e8 == 0, "BUG-09 E2E drift != 0")?;

        let evs: Vec<VaultEventRecord> =
            read_jsonl(&dir.0.join("M3_CycleV2").join("events.jsonl"))?;
        let fdd = evs.iter().find_map(|ev| match ev {
            VaultEventRecord::FlightBlackbox60s(r) if r.trigger == FlightTrigger::FastDd500bp => {
                Some(r)
            }
            _ => None,
        });
        check(
            fdd.is_some_and(|r| r.mae_bps >= 500.0 && r.mark_px_e8 == 94 * E8 + 50_000_000),
            &format!("BUG-09 wide-spread BBO fast_dd_500bp failed: {fdd:?}"),
        )?;

        // Unit test FlightRecorder::should_emit_tier back-to-back IsolatedLiquidation < 300s vs NearLiq/FastDd dedup
        let mut fr = FlightRecorder::new();
        let tier = CapitalTier::tier100();
        let t_a = 1_000 * SEC;
        let t_b = t_a + 10 * SEC; // 10s < 300s FLIGHT_DEDUP_WINDOW_NS
        let t_c = t_a + FLIGHT_DEDUP_WINDOW_NS;
        check(
            fr.should_emit_tier(
                0,
                tier,
                0,
                Side::Long,
                FlightTrigger::IsolatedLiquidation,
                t_a,
            ) && fr.should_emit_tier(
                0,
                tier,
                0,
                Side::Long,
                FlightTrigger::IsolatedLiquidation,
                t_b,
            ),
            "BUG-09: IsolatedLiquidation must NEVER be deduplicated within 300s",
        )?;
        check(
            fr.should_emit_tier(0, tier, 0, Side::Long, FlightTrigger::NearLiq10pct, t_a)
                && !fr.should_emit_tier(0, tier, 0, Side::Long, FlightTrigger::NearLiq10pct, t_b)
                && fr.should_emit_tier(0, tier, 0, Side::Long, FlightTrigger::NearLiq10pct, t_c),
            "NearLiq10pct must still deduplicate within 300s",
        )?;
        check(
            fr.should_emit_tier(0, tier, 0, Side::Long, FlightTrigger::FastDd500bp, t_a)
                && !fr.should_emit_tier(0, tier, 0, Side::Long, FlightTrigger::FastDd500bp, t_b)
                && fr.should_emit_tier(0, tier, 0, Side::Long, FlightTrigger::FastDd500bp, t_c),
            "FastDd500bp must still deduplicate within 300s",
        )?;
    }

    Ok(())
}

#[test]
fn test_6_bv07_oi_i128_carryover_retrocompat_and_64_portfolio_e2e_zero_drift() -> TestResult {
    // 1. Layout check & JSON deserialization retrocompat + >i64::MAX u64/i128 OI
    check(
        size_of::<MarketBar1mSlot>() == 256 && size_of::<MarketBar1mSlot>() <= 256,
        "MarketBar1mSlot must be 256 bytes",
    )?;
    let legacy_json = r#"{"type":"FundingTick","recv_ns":5000000000,"exch_ns":5000000000,"symbol":"SOLUSDT","funding_rate":0.0001,"next_funding_ns":28805000000000,"mark_price_e8":10000000000}"#;
    let ev_leg: LiveEvent = serde_json::from_str(legacy_json)?;
    check(
        matches!(
            ev_leg,
            LiveEvent::FundingTick {
                open_interest_e8: None,
                ..
            }
        ),
        &format!("legacy FundingTick must deserialize open_interest_e8=None: {ev_leg:?}"),
    )?;

    let pepe_oi: i128 = 15_000_000_000_000_000_000_i128; // > i64::MAX, <= u64::MAX
    let pepe_json = r#"{"type":"FundingTick","recv_ns":6000000000,"exch_ns":6000000000,"symbol":"1000PEPEUSDT","funding_rate":0.0001,"next_funding_ns":28805000000000,"mark_price_e8":100000000,"open_interest_e8":15000000000000000000}"#;
    let ev_pepe: LiveEvent = serde_json::from_str(pepe_json)?;
    check(
        matches!(
            ev_pepe,
            LiveEvent::FundingTick {
                open_interest_e8: Some(v),
                ..
            } if v == pepe_oi
        ),
        &format!("1000PEPEUSDT >i64::MAX OI deserialization failed: {ev_pepe:?}"),
    )?;

    // 2. Full 16 x 4 = 64 portfolio E2E across all 24 symbols with 3 market_1m pulses
    let dir = TempDirGuard::new("t6_bv07_64p")?;
    let mut run = AblationRunner::new(0.0, 60);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, SEC)?;

    // Pulse 1 (t = 65s): before any OI -> close_oi_e8 == None for all 24 symbols!
    run.process_event(&ev_book(
        65 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Feed 1000PEPEUSDT FundingTick with OI = 15_000_000_000_000_000_000 (deserialized from JSON!)
    let mut ev_pepe_p2 = ev_pepe;
    if let LiveEvent::FundingTick {
        ref mut recv_ns,
        ref mut exch_ns,
        ..
    } = ev_pepe_p2
    {
        *recv_ns = 90 * SEC;
        *exch_ns = 90 * SEC;
    }
    run.process_event(&ev_pepe_p2)?;

    // Pulse 2 (t = 130s): 1000PEPEUSDT close_oi_e8 == Some(pepe_oi), all other 23 symbols == None
    run.process_event(&ev_book(
        130 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Delta FundingTick on 1000PEPEUSDT omitting OI (open_interest_e8: None)
    run.process_event(&ev_funding(
        160 * SEC,
        "1000PEPEUSDT",
        0.0002,
        100_000_000,
        100_000_000,
        false,
        None,
    ))?;

    // Pulse 3 (t = 195s): 1000PEPEUSDT carries over exact Some(pepe_oi)!
    run.process_event(&ev_book(
        195 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let summary = run.finish(0)?;

    // Verify 64 portfolios, M_CUM_REF == 344, zero drift, and all 29 differential fields x 4 tiers = 116 tuples
    let diffs: [&[(CapitalTier, _)]; 29] = [
        &summary.m3_v2_minus_m3_ref,
        &summary.m5_heavy_v2_minus_m5_heavy_ref,
        &summary.m5_heavy_v2_minus_m3_v2,
        &summary.m5_heavy_ref_minus_m3_ref,
        &summary.m4_fortress_v3_minus_m4_ref,
        &summary.m4_ref_minus_m3_ref,
        &summary.m4_fortress_v3_minus_m3_v2,
        &summary.m3_v3_minus_m3_v2,
        &summary.m3_v3_minus_m3_ref,
        &summary.m5_heavy_v3_minus_m5_heavy_v2,
        &summary.m5_heavy_v3_minus_m5_heavy_ref,
        &summary.m5_heavy_v3_minus_m3_v3,
        &summary.m4_v3_minus_m4_fortress_v3,
        &summary.m4_v3_minus_m4_ref,
        &summary.m4_v4_minus_m4_fortress_v3,
        &summary.m4_v4_minus_m4_v3,
        &summary.m4_v4_minus_m4_ref,
        &summary.m4_manual_minus_m4_ref,
        &summary.m4_manual_minus_m4_fortress_v3,
        &summary.m3_manual_minus_m3_ref,
        &summary.m3_manual_minus_m3_v2,
        &summary.m5_manual_minus_m5_heavy_ref,
        &summary.m5_manual_minus_m5_heavy_v2,
        &summary.m3_t01_minus_m3_ref,
        &summary.m3_t01_minus_m3_v3,
        &summary.m5_heavy_t01_minus_m5_heavy_ref,
        &summary.m5_heavy_t01_minus_m5_heavy_v3,
        &summary.m4_t01_minus_m4_ref,
        &summary.m4_t01_minus_m4_v3,
    ];
    let total_diff_tuples: usize = diffs.iter().map(|d| d.len()).sum();
    check(
        summary.portfolios.len() == 64
            && summary.m_cum_ref == 344
            && M_CUM_REF == 344
            && summary.global_max_abs_drift_e8 == 0
            && diffs.iter().all(|d| d.len() == 4)
            && total_diff_tuples == 116,
        &format!(
            "64-portfolio summary invariants failed: ports={} m_cum={} drift={} diff_tuples={total_diff_tuples}",
            summary.portfolios.len(),
            summary.m_cum_ref,
            summary.global_max_abs_drift_e8
        ),
    )?;

    let mkt_recs: Vec<Market1mRecord> = read_jsonl(&dir.0.join("market_1m.jsonl"))?;
    check(
        mkt_recs.len() == 3,
        &format!("expected 3 market_1m pulses, got {}", mkt_recs.len()),
    )?;
    for (idx, rec) in mkt_recs.iter().enumerate() {
        check(
            rec.symbols.len() == 24,
            &format!(
                "pulse {}: expected 24 symbols, got {}",
                idx + 1,
                rec.symbols.len()
            ),
        )?;
    }

    // Pulse 1: all 24 symbols have close_oi_e8 == None (never Some(0)!)
    check(
        mkt_recs[0].symbols.iter().all(|s| s.close_oi_e8.is_none()),
        "pulse 1 before OI must have close_oi_e8 == None for all 24 symbols",
    )?;
    // Pulse 2: 1000PEPEUSDT == Some(pepe_oi), all other 23 symbols == None
    for s in &mkt_recs[1].symbols {
        let exp = (s.symbol == "1000PEPEUSDT").then_some(pepe_oi);
        check(
            s.close_oi_e8 == exp,
            &format!(
                "pulse 2 symbol {} expected close_oi_e8={exp:?}, got {:?}",
                s.symbol, s.close_oi_e8
            ),
        )?;
    }
    // Pulse 3: 1000PEPEUSDT carries over exact Some(pepe_oi) after delta FundingTick omitting OI!
    for s in &mkt_recs[2].symbols {
        let exp = (s.symbol == "1000PEPEUSDT").then_some(pepe_oi);
        check(
            s.close_oi_e8 == exp,
            &format!(
                "pulse 3 symbol {} expected carryover close_oi_e8={exp:?}, got {:?}",
                s.symbol, s.close_oi_e8
            ),
        )?;
    }

    Ok(())
}
