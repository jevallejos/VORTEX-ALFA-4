#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::mem::{size_of, size_of_val};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::{json, Value};
use vortex_alfa::application::ablation_bg01_eval::Bg01Slot;
use vortex_alfa::application::ablation_bg01_tracker::Bg01ArmTray;
use vortex_alfa::application::ablation_cycle_counters::CycleExtremaState;
use vortex_alfa::application::ablation_dir_drift::DirDriftSymbolState;
use vortex_alfa::application::ablation_fifo::FifoDualClockEngine;
use vortex_alfa::application::ablation_flight_types::FlightSample1s;
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_manual_reserve::ManualReserveState;
use vortex_alfa::application::ablation_manual_state::{
    ManualCmdDedupRing, ManualCooldownTable, ManualCycleState, MANUAL_CMD_RING_CAP,
};
use vortex_alfa::application::ablation_metrics::{
    build_arm_snapshot, diff_pair, MarkoutTracker, RingQuantileBuffer,
};
use vortex_alfa::application::ablation_runner::AblationRunner;
use vortex_alfa::application::ablation_target_cycle::TargetCycleState;
use vortex_alfa::application::ablation_telemetry::calc_liq_px_e8;
use vortex_alfa::application::ablation_trade_traj::TradeTrajectory5;
use vortex_alfa::application::ablation_v43_sensors::{EntryMicroSnap, ExitMicroSnap};
use vortex_alfa::domain::arms::universes::{all_v43_tradeable_union, ORACLE_SYMBOL};
use vortex_alfa::domain::signals::ablation_types::{ArmId, CapitalTier, LiveEvent};
use vortex_alfa::domain::types::{BookTop, PriceE8, QtyE8, Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;

const _: () = assert!(size_of::<ManualReserveState>() == 64);
const _: () = assert!(size_of::<ManualCycleState>() == 128);
const _: () = assert!(size_of::<ManualCooldownTable>() == 1024);
const _: () = assert!(size_of::<ManualCmdDedupRing>() == 2088);
const _: () = assert!(MANUAL_CMD_RING_CAP == 256);
const _: () = assert!(size_of::<Bg01Slot>() == 144);
const _: () = assert!(size_of::<[Bg01ArmTray; 16]>() <= 327_680);
const _: () = assert!(size_of::<TargetCycleState>() == 128);
const _: () = assert!(size_of::<FlightSample1s>() == 72);
const _: () = assert!(size_of::<TradeTrajectory5>() <= 72);
const _: () = assert!(size_of::<DirDriftSymbolState>() == 5_824);
const _: () = assert!(size_of::<EntryMicroSnap>() == 56);
const _: () = assert!(size_of::<ExitMicroSnap>() == 48);
const _: () = assert!(size_of::<CycleExtremaState>() == 64);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43c1_{tag}_{}_{seq}", std::process::id()));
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
    let tmp = dir.join(format!(".{name}.json.tmp"));
    let dst = dir.join(format!("{name}.json"));
    fs::write(&tmp, body.as_bytes())?;
    fs::rename(&tmp, &dst)?;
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
    for (idx, sym) in all_v43_tradeable_union().into_iter().enumerate() {
        let dt = t0 + ((idx as i64) + 1) * MS;
        run.process_event(&ev_spec(dt, sym, 100_000, 100_000))?;
        run.process_event(&ev_obbo(dt, sym, 100 * E8, 100 * E8 + 100_000))?;
        run.process_event(&ev_book(
            dt,
            sym,
            100 * E8,
            100 * E8 + 100_000,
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

fn verify_live_matrix(
    path: &Path,
    prev_seq: &mut u64,
    expected_status: &str,
) -> Result<(usize, Value), Box<dyn Error>> {
    let raw = fs::read_to_string(path)?;
    check(
        !raw.as_bytes().contains(&0),
        "live_matrix.json contains NUL bytes",
    )?;
    let val: Value = serde_json::from_str(&raw)?;
    check(
        val["schema_version"] == 1
            && val["status"] == expected_status
            && val["m_cum_ref"] == 344
            && val["global_max_abs_drift_e8"] == 0,
        "live_matrix header contract mismatch",
    )?;
    let t_crit = val["t_crit_ref"].as_f64().ok_or("t_crit_ref must be f64")?;
    check(
        (t_crit - 4.1806).abs() < 1e-9,
        "t_crit_ref must equal 4.1806",
    )?;
    let seq = val["live_seq"].as_u64().ok_or("live_seq must be u64")?;
    check(seq > *prev_seq, "live_seq must be strictly monotonic")?;
    *prev_seq = seq;

    let ports = val["portfolios"]
        .as_array()
        .ok_or("portfolios must be array")?;
    check(
        ports.len() == 64,
        "live_matrix must contain exact 64 portfolios",
    )?;
    for (ai, &exp_arm) in ArmId::ALL.iter().enumerate() {
        for (ti, &exp_tier) in CapitalTier::ALL.iter().enumerate() {
            let p = &ports[ai * CapitalTier::ALL.len() + ti];
            let arm: ArmId = serde_json::from_value(p["arm"].clone())?;
            let tier: CapitalTier = serde_json::from_value(p["tier"].clone())?;
            check(
                arm == exp_arm && tier == exp_tier,
                "portfolios order must match canonical ArmId::ALL x CapitalTier::ALL",
            )?;
            let op = p["op_wallet_e8"].as_i64().map(i128::from).ok_or("op")?;
            let upnl = p["upnl_e8"].as_i64().map(i128::from).ok_or("upnl")?;
            let vl = p["vault_locked_e8"].as_i64().map(i128::from).ok_or("vl")?;
            let mr = p["manual_reserve_e8"]
                .as_i64()
                .map(i128::from)
                .ok_or("mr")?;
            let eq = p["e_total_mtm_e8"].as_i64().map(i128::from).ok_or("eq")?;
            check(
                p["max_abs_drift_e8"] == 0 && eq == op + upnl + vl + mr,
                "portfolio zero-drift i128 E8 parity mismatch",
            )?;
        }
    }
    Ok((raw.len(), val))
}

#[test]
fn test_1_manual_cmd_dedup_o1_ring_and_burst_idempotency() -> TestResult {
    let mut ring = ManualCmdDedupRing::new();
    check(
        size_of::<ManualCmdDedupRing>() == 2088
            && size_of_val(&ring) == 2088
            && MANUAL_CMD_RING_CAP == 256
            && !ring.contains(0),
        "ManualCmdDedupRing initial O(1) size/cap contract failed",
    )?;
    for k in 1_u64..=5_200 {
        ring.record(k);
        if k.is_multiple_of(1_000) {
            check(size_of_val(&ring) == 2088, "ring size changed")?;
        }
    }
    check(size_of_val(&ring) == 2088, "final ring size != 2088")?;
    for k in 1_u64..=4_944 {
        check(!ring.contains(k), "evicted key still in ring")?;
    }
    for k in 4_945_u64..=5_200 {
        check(ring.contains(k), "latest 256 key missing from ring")?;
    }

    let dir = TempDirGuard::new("dedup_burst")?;
    let (vault_dir, cmd_dir) = (dir.0.join("vault"), dir.0.join("cmds"));
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&vault_dir, false)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    seed_24_specs_and_books(&mut run, 100)?;
    let t_open = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;

    // Move SOLUSDT to +50 bps ($100.50) so ManualPositionClose is positive (no reserve needed)
    // and stays well below set_target >= 150 bps.
    let mut t = t_open + 2 * SEC;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        100 * E8 + 50_000_000,
        100 * E8 + 50_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let schedule: [(i64, &str, &str); 13] = [
        (
            1,
            "b-1",
            r#"{"cmd_id":"b-1","arm":"M4Manual","tier":"Tier100","op":"set_target","target_bps":150}"#,
        ),
        (
            1,
            "b-2",
            r#"{"cmd_id":"b-2","arm":"M4Manual","tier":"Tier200","op":"set_target","target_bps":200}"#,
        ),
        (
            2,
            "b-3",
            r#"{"cmd_id":"b-3","arm":"M4Manual","tier":"Tier1000","op":"set_target","target_bps":220}"#,
        ),
        (
            1,
            "b-4",
            r#"{"cmd_id":"b-4","arm":"M4Manual","tier":"Tier2000","op":"set_target","target_bps":240}"#,
        ),
        (
            2,
            "b-5",
            r#"{"cmd_id":"b-5","arm":"M4Manual","tier":"Tier100","op":"set_target","target_bps":260}"#,
        ),
        (
            1,
            "b-6",
            r#"{"cmd_id":"b-6","arm":"M4Manual","tier":"Tier200","op":"set_target","target_bps":280}"#,
        ),
        (
            2,
            "b-7",
            r#"{"cmd_id":"b-7","arm":"M4Manual","tier":"Tier1000","op":"set_target","target_bps":300}"#,
        ),
        (
            1,
            "b-8",
            r#"{"cmd_id":"b-8","arm":"M4Manual","tier":"Tier2000","op":"set_target","target_bps":320}"#,
        ),
        (
            1,
            "b-9",
            r#"{"cmd_id":"b-9","arm":"M4Manual","tier":"Tier100","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Long"}"#,
        ),
        (
            2,
            "b-10",
            r#"{"cmd_id":"b-10","arm":"M4Manual","tier":"Tier100","op":"set_target","target_bps":0}"#,
        ),
        (
            1,
            "b-11",
            r#"{"cmd_id":"b-11","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Long"}"#,
        ),
        (
            2,
            "b-12",
            r#"{"cmd_id":"b-12","arm":"M4Manual","tier":"Tier1000","action":"ManualCycleFlush"}"#,
        ),
        (
            1,
            "b-13",
            r#"{"cmd_id":"b-13","arm":"M4Manual","tier":"Tier2000","action":"ManualCycleFlush"}"#,
        ),
    ];
    for (idx, (gap_s, id, body)) in schedule.iter().enumerate() {
        t += gap_s * SEC;
        write_cmd_atomic(&cmd_dir, &format!("{idx:02}_1_ok"), body)?;
        let dup_same = json!({"cmd_id": id, "arm": "M4Manual", "tier": "Tier200", "op": "set_target", "target_bps": 0}).to_string();
        write_cmd_atomic(&cmd_dir, &format!("{idx:02}_2_dup_same"), &dup_same)?;
        if idx > 0 {
            let dup_prev = json!({"cmd_id": "b-1", "arm": "M4Manual", "tier": "Tier100", "op": "set_target", "target_bps": 0}).to_string();
            write_cmd_atomic(&cmd_dir, &format!("{idx:02}_3_dup_cross"), &dup_prev)?;
        }
        run.process_event(&ev_book(
            t,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?;
        check(
            fs::read_dir(&cmd_dir)?.filter_map(Result::ok).count() == 0,
            "cmd_dir not empty after poll",
        )?;
    }

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_1 drift != 0")?;

    let ev_raw = fs::read_to_string(vault_dir.join("M4_Manual").join("events.jsonl"))?;
    let evs: Vec<Value> = ev_raw
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(serde_json::from_str)
        .collect::<Result<_, _>>()?;
    let acks: BTreeSet<String> = evs
        .iter()
        .filter(|e| e["event_type"] == "manual_command_ack")
        .filter_map(|e| e["cmd_id"].as_str().map(str::to_owned))
        .collect();
    let closed_ok = ["b-9", "b-11"].iter().all(|cid| {
        evs.iter().any(|e| {
            e["event_type"] == "manual_command_ack" && e["cmd_id"] == *cid && e["closed_count"] == 1
        })
    }) && ["b-12", "b-13"].iter().all(|cid| {
        evs.iter().any(|e| {
            e["event_type"] == "manual_command_ack"
                && e["cmd_id"] == *cid
                && e["cycles_completed"] == 1
        })
    });
    let dup_cnt = evs
        .iter()
        .filter(|e| {
            e["event_type"] == "manual_command_rejected" && e["reason"] == "duplicate_cmd_id"
        })
        .count();
    check(
        acks.len() == 13 && closed_ok && dup_cnt == 25,
        &format!(
            "expected 13 acks (closes ok={closed_ok}) and 25 duplicate_cmd_id rejects, got {} / {dup_cnt}",
            acks.len()
        ),
    )?;
    Ok(())
}

#[test]
fn test_2_live_matrix_reused_buffers_consecutive_1hz_flushes_and_shrink_parity() -> TestResult {
    let dir = TempDirGuard::new("live_buf_shrink")?;
    let (vault_dir, cmd_dir, live_path) = (
        dir.0.join("vault"),
        dir.0.join("cmds"),
        dir.0.join("live_matrix.json"),
    );
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&vault_dir, false)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    let _t_open = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;

    let mut prev_seq = 0_u64;
    let mut prev_upnl = i64::MIN;
    for k in 0_i64..12 {
        let ts = (17 + k) * SEC;
        let bid = 100 * E8 + (k + 1) * 500_000;
        let pulse = run.process_event(&ev_book(
            ts,
            "SOLUSDT",
            bid,
            bid + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        check(pulse.is_none(), "unexpected early 60s pulse")?;
        let (_, val) = verify_live_matrix(&live_path, &mut prev_seq, "RUNNING")?;
        check(
            val["total_open_positions"] == 64,
            "all 64 portfolios must hold 1 open position during 1Hz ticks",
        )?;
        let ports = val["portfolios"].as_array().ok_or("ports")?;
        let p = ports
            .iter()
            .find(|x| x["arm"] == "M3CycleV2" && x["tier"] == "Tier100")
            .ok_or("missing M3CycleV2 Tier100")?;
        let upnl = p["upnl_e8"].as_i64().ok_or("upnl_e8")?;
        check(upnl > prev_upnl, "1Hz uPnL did not advance monotonically")?;
        prev_upnl = upnl;
    }

    for (i, tier) in CapitalTier::ALL.iter().enumerate() {
        let cmd = json!({
            "cmd_id": format!("flush-{}", i + 1),
            "arm": "M4Manual",
            "tier": tier.label(),
            "action": "ManualCycleFlush"
        });
        write_cmd_atomic(&cmd_dir, &format!("flush_{i}"), &cmd.to_string())?;
    }
    run.process_event(&ev_book(
        30 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let (_, after_shrink) = verify_live_matrix(&live_path, &mut prev_seq, "RUNNING")?;
    check(
        after_shrink["total_open_positions"] == 60,
        "ManualCycleFlush must shrink open positions 64 -> 60",
    )?;

    let pulse = run.process_event(&ev_book(
        62 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    check(pulse.is_some(), "expected 60s pulse at 62s")?;
    let (pulse_bytes, pulse_val) = verify_live_matrix(&live_path, &mut prev_seq, "PULSE")?;
    check(pulse_val["pulse_seq"] == 1, "pulse_seq must be 1")?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_2 drift != 0")?;
    let (final_bytes, final_val) = verify_live_matrix(&live_path, &mut prev_seq, "FINAL_SUMMARY")?;
    check(
        final_val["total_open_positions"] == 0 && final_bytes < pulse_bytes,
        &format!(
            "FINAL_SUMMARY must shrink live_matrix payload ({final_bytes} vs {pulse_bytes}) with 0 open positions"
        ),
    )?;
    Ok(())
}

#[test]
fn test_3_f64_guards_fifo_book_reuse_and_repr_c_size_of_contracts() -> TestResult {
    let bt_ok = BookTop::new(
        PriceE8::new(100 * E8)?,
        PriceE8::new(100 * E8 + 100_000)?,
        QtyE8::new(E8)?,
        QtyE8::new(E8)?,
    )?;
    let bt_max = BookTop::new(
        PriceE8::new(i64::MAX)?,
        PriceE8::new(i64::MAX)?,
        QtyE8::new(E8)?,
        QtyE8::new(E8)?,
    )?;
    let bt_wide = BookTop::new(
        PriceE8::new(1)?,
        PriceE8::new(i64::MAX)?,
        QtyE8::new(E8)?,
        QtyE8::new(E8)?,
    )?;
    check(
        bt_ok.spread_bps().is_finite()
            && bt_ok.spread_bps() > 0.0
            && bt_max.spread_bps().is_finite()
            && bt_wide.spread_bps().is_finite(),
        "BookTop::spread_bps must remain finite across all valid inputs",
    )?;

    let mut rqb = RingQuantileBuffer::new();
    check(
        rqb.quantile(f64::NAN) == 0.0 && rqb.quantile(f64::INFINITY) == 0.0,
        "empty RingQuantileBuffer must guard NaN/Inf quantiles to 0.0",
    )?;
    for v in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, 10.0, 20.0] {
        rqb.push(v);
    }
    check(
        rqb.quantile(f64::NAN) == 0.0
            && rqb.quantile(f64::NEG_INFINITY) == 0.0
            && (rqb.quantile(0.5) - 15.0).abs() < 1e-12,
        "RingQuantileBuffer must ignore non-finite pushes and guard non-finite q",
    )?;

    check(
        calc_liq_px_e8(Side::Long, 0) == 1
            && calc_liq_px_e8(Side::Short, 0) == 1
            && calc_liq_px_e8(Side::Long, -1) == 1
            && calc_liq_px_e8(Side::Short, i64::MAX) >= 1,
        "calc_liq_px_e8 edge guards failed",
    )?;

    let empty_q = RingQuantileBuffer::new();
    let empty_mk = MarkoutTracker::new();
    let empty_books = BTreeMap::new();
    let mut snap_nan_a = build_arm_snapshot(
        &PortfolioLedger::new(ArmId::M3CycleV2, CapitalTier::tier100()),
        0,
        &empty_q,
        &empty_q,
        &empty_mk,
        &empty_books,
        None,
    )?;
    let mut snap_inf_b = build_arm_snapshot(
        &PortfolioLedger::new(ArmId::M3Ref, CapitalTier::tier100()),
        0,
        &empty_q,
        &empty_q,
        &empty_mk,
        &empty_books,
        None,
    )?;
    (
        snap_nan_a.mae_p95_bps,
        snap_nan_a.mae_p99_bps,
        snap_nan_a.win_rate,
    ) = (f64::NAN, f64::INFINITY, f64::NEG_INFINITY);
    (
        snap_inf_b.mae_p95_bps,
        snap_inf_b.mae_p99_bps,
        snap_inf_b.win_rate,
    ) = (f64::INFINITY, f64::NAN, f64::NAN);
    let diffs = diff_pair(&[snap_nan_a, snap_inf_b], ArmId::M3CycleV2, ArmId::M3Ref);
    check(diffs.len() == 1, "diff_pair must emit 1 tier diff")?;
    let d = diffs[0].1;
    check(
        d.net_usd_diff == 0.0
            && d.equity_mtm_usd_diff == 0.0
            && d.mae_p95_diff_bps == 0.0
            && d.mae_p99_diff_bps == 0.0
            && d.win_rate_diff == 0.0
            && d.liquidations_diff == 0,
        "diff_pair propagated NaN/Inf instead of clamping to 0.0",
    )?;

    let mut fifo = FifoDualClockEngine::new(0.0);
    let b5_1 = [
        [100 * E8, 10 * E8],
        [99 * E8, 20 * E8],
        [98 * E8, 30 * E8],
        [97 * E8, 40 * E8],
        [96 * E8, 50 * E8],
    ];
    let a5_1 = [
        [101 * E8, 11 * E8],
        [102 * E8, 21 * E8],
        [103 * E8, 31 * E8],
        [104 * E8, 41 * E8],
        [105 * E8, 51 * E8],
    ];
    fifo.on_book("SOLUSDT", 1_000, 1_000, &b5_1, &a5_1);
    let sb1 = fifo.book("SOLUSDT").ok_or("missing SOLUSDT book step 1")?;
    check(
        sb1.bids.len() == 5 && sb1.asks.len() == 5 && sb1.bids == b5_1 && sb1.asks == a5_1,
        "step 1 5-level book mismatch",
    )?;

    let b1 = [[100 * E8 + 500_000, 7 * E8]];
    let a1 = [[101 * E8 + 500_000, 9 * E8]];
    fifo.on_book("SOLUSDT", 2_000, 2_000, &b1, &a1);
    let sb2 = fifo.book("SOLUSDT").ok_or("missing SOLUSDT book step 2")?;
    check(
        sb2.bids.len() == 1 && sb2.asks.len() == 1 && sb2.bids == b1 && sb2.asks == a1,
        "step 2 1-level shrink retained stale levels",
    )?;

    let b5_2 = [
        [102 * E8, 2 * E8],
        [101 * E8, 4 * E8],
        [100 * E8, 6 * E8],
        [99 * E8, 8 * E8],
        [98 * E8, 10 * E8],
    ];
    let a5_2 = [
        [103 * E8, 3 * E8],
        [104 * E8, 5 * E8],
        [105 * E8, 7 * E8],
        [106 * E8, 9 * E8],
        [107 * E8, 11 * E8],
    ];
    fifo.on_book("SOLUSDT", 3_000, 3_000, &b5_2, &a5_2);
    let sb3 = fifo.book("SOLUSDT").ok_or("missing SOLUSDT book step 3")?;
    check(
        sb3.bids.len() == 5 && sb3.asks.len() == 5 && sb3.bids == b5_2 && sb3.asks == a5_2,
        "step 3 5-level refill mismatch",
    )?;

    check(
        size_of::<ManualReserveState>() == 64
            && size_of::<ManualCycleState>() == 128
            && size_of::<ManualCooldownTable>() == 1024
            && size_of::<ManualCmdDedupRing>() == 2088
            && size_of::<Bg01Slot>() == 144
            && size_of::<[Bg01ArmTray; 16]>() <= 327_680
            && size_of::<TargetCycleState>() == 128
            && size_of::<FlightSample1s>() == 72
            && size_of::<TradeTrajectory5>() <= 72
            && size_of::<DirDriftSymbolState>() == 5_824
            && size_of::<EntryMicroSnap>() == 56
            && size_of::<ExitMicroSnap>() == 48
            && size_of::<CycleExtremaState>() == 64,
        "#[repr(C)] size_of contract failed",
    )?;
    Ok(())
}
