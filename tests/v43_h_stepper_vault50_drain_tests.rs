#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::BTreeMap;
use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::Value;
use vortex_alfa::application::ablation_runner::AblationRunner;
use vortex_alfa::application::ablation_vault_types::VaultLatestState;
use vortex_alfa::domain::arms::policy_for;
use vortex_alfa::domain::arms::universes::{
    all_v43_tradeable_union, M3_11, M5_HEAVY_17, ORACLE_SYMBOL, UNIVERSE_18,
};
use vortex_alfa::domain::signals::ablation_types::{ArmId, CapitalTier, LiveEvent};
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43h_{tag}_{}_{seq}", std::process::id()));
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

fn trigger_signal_only(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
) -> Result<i64, Box<dyn Error>> {
    let (bq0, jump, obump) = (1_000 * E8, px / 500, px / 250);
    let (ob_bid, ob_ask, otr_px, bq_book, aq_book) = match side {
        Side::Long => (px + obump, px + obump + tick, px + obump, 5_000 * E8, E8),
        Side::Short => (px - obump, px - obump + tick, px - obump, E8, 5_000 * E8),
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
    ];
    for ev in &seq {
        run.process_event(ev)?;
    }
    Ok(t0 + 5 * SEC + 20 * MS)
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
    let bq1 = 5_000 * E8;
    let fill_tr_side = if side == Side::Long {
        Side::Short
    } else {
        Side::Long
    };
    let fill_px = if side == Side::Long { px } else { px + tick };
    let t = trigger_signal_only(run, t0, sym, side, px, tick)?;
    run.process_event(&ev_trade(
        t + 10 * MS,
        sym,
        fill_tr_side,
        fill_px,
        bq1 + fill_qty,
    ))?;
    run.process_event(&ev_obbo(t + 20 * MS, sym, px, px + tick))?;
    run.process_event(&ev_book(
        t + 30 * MS,
        sym,
        px,
        px + tick,
        1_000 * E8,
        1_000 * E8,
    ))?;
    Ok(t + 30 * MS)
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

fn read_json_value(path: &Path) -> Result<Value, Box<dyn Error>> {
    Ok(serde_json::from_str(&fs::read_to_string(path)?)?)
}

fn read_jsonl_values(path: &Path) -> Result<Vec<Value>, Box<dyn Error>> {
    if !path.is_file() {
        return Ok(Vec::new());
    }
    fs::read_to_string(path)?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<Value>(l).map_err(Into::into))
        .collect()
}

#[test]
fn test_1_target01_ref_defenses_net50_50_and_cycle_totals() -> TestResult {
    for (arm, syms) in [
        (ArmId::M3Target01, M3_11.as_slice()),
        (ArmId::M5HeavyTarget01, M5_HEAVY_17.as_slice()),
        (ArmId::M4Target01, UNIVERSE_18.as_slice()),
    ] {
        let p = policy_for(arm);
        check(
            p.allowed_symbols() == syms
                && p.max_entry_sigma_60s_bps().is_none()
                && p.stub_hyper_cap_wop_scaled().is_none()
                && !p.uses_storm_shield_a24()
                && !p.uses_dir_drift_exp05()
                && p.uses_emergency_pruning_2a_2b()
                && !p.uses_treasury_option_a_plus()
                && p.target_cycle_sweeps_vault(),
            &format!("{arm:?}: Target01 Ref+NET_50_50 policy invariant failed"),
        )?;
    }

    let dir = TempDirGuard::new("t01_net50")?;
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;
    let mut t = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t += 5 * SEC;
    let bid_up = 100 * E8 + 55_000_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bid_up,
        bid_up + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = ((t / MIN) + 2) * MIN;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let lm = read_json_value(&live_path)?;
    check(
        latest.unlimited_runtime && lm["unlimited_runtime"] == true,
        "unlimited_runtime missing",
    )?;
    check(
        !latest.global_drain_mode && lm["global_drain_mode"] == false,
        "drain must default false",
    )?;
    check(
        latest.uptime_secs > 0 && lm["uptime_secs"].as_u64() == Some(latest.uptime_secs),
        "uptime mismatch",
    )?;
    check(
        latest.cycle_totals.by_group.m3 == 4
            && latest.cycle_totals.by_group.m5 == 4
            && latest.cycle_totals.by_group.m4 == 4
            && latest.cycle_totals.global == 12,
        &format!("unexpected cycle_totals: {:?}", latest.cycle_totals),
    )?;
    let sum = run.finish(0)?;
    check(
        sum.global_max_abs_drift_e8 == 0,
        "Target01 NET_50_50 drift != 0",
    )?;
    for p in &sum.portfolios {
        if matches!(
            p.arm,
            ArmId::M3Target01 | ArmId::M5HeavyTarget01 | ArmId::M4Target01
        ) {
            let cf = p
                .cycle_flush
                .as_ref()
                .ok_or("missing Target01 cycle_flush")?;
            check(
                cf.cycles_completed == 1 && cf.vault_locked_e8 > 0 && p.max_abs_drift_e8 == 0,
                &format!(
                    "{:?}@{:?}: Target01 must complete 1 cycle & sweep NET_50_50",
                    p.arm, p.tier
                ),
            )?;
        }
    }
    Ok(())
}

#[test]
fn test_2_m4manual_set_target_hard_lock_auto_flush_preserves_f15_and_cycles() -> TestResult {
    let dir = TempDirGuard::new("m4_stepper")?;
    let cmd_dir = dir.0.join("cmds");
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Reject non-M4Manual arm and out-of-range target_bps > 590
    write_cmd_atomic(
        &cmd_dir,
        "01_bad_arm",
        r#"{"cmd_id":"101","op":"set_target","arm":"M3Ref","tier":"Tier200","target_bps":50}"#,
    )?;
    write_cmd_atomic(
        &cmd_dir,
        "02_bad_range",
        r#"{"cmd_id":"102","op":"set_target","arm":"M4Manual","tier":"Tier200","target_bps":591}"#,
    )?;

    let mut t = 10 * SEC;
    for _w in 1..=5 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        t = ((t / MIN) + 2) * MIN;
    }
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Read Fondo 1/5 before arming M4Manual stepper at +1.50% (150 bps)
    let st_pre = read_json_value(&live_path)?;
    let port_map: BTreeMap<&str, &Value> = st_pre["portfolios"]
        .as_array()
        .ok_or("ports")?
        .iter()
        .filter_map(|p| p["arm"].as_str().map(|a| (a, p)))
        .collect();
    let mr_before = port_map["M4Manual"]["manual_reserve_e8"]
        .as_i64()
        .unwrap_or(0);
    check(
        mr_before > 0 && port_map["M4Manual"]["target_bps"] == 0,
        "M4Manual must accumulate F1/5 and start target_bps=0",
    )?;

    // Valid SetManualTarget = 150 (+1.50%)
    write_cmd_atomic(
        &cmd_dir,
        "03_set_150",
        r#"{"cmd_id":"103","op":"set_target","arm":"M4Manual","tier":"Tier200","target_bps":150}"#,
    )?;
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let st_armed = read_json_value(&live_path)?;
    let m4m_armed = st_armed["portfolios"]
        .as_array()
        .ok_or("p")?
        .iter()
        .find(|p| p["arm"] == "M4Manual")
        .ok_or("m4m")?;
    check(
        m4m_armed["target_bps"] == 150,
        "SetManualTarget=150 not reflected in live_matrix.json",
    )?;

    // Open trade in M4Manual and cross +1.50% post-taker -> fires CycleTargetFlush + sweeps NET_50_50 + preserves F1/5
    t += 5 * SEC;
    t = open_pos_causal(
        &mut run,
        t,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t += 3 * SEC;
    let bid_150 = 100 * E8 + 700_000_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bid_150,
        bid_150 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    t += 2 * SEC;
    let lm_after = read_json_value(&live_path)?;
    let m4m_after = lm_after["portfolios"]
        .as_array()
        .ok_or("p")?
        .iter()
        .find(|p| p["arm"] == "M4Manual")
        .ok_or("m4m")?;
    check(
        m4m_after["cycles_completed"].as_u64() == Some(1)
            && m4m_after["target_bps"] == 150
            && m4m_after["vault_locked_e8"].as_i64().unwrap_or(0) > 0
            && m4m_after["manual_reserve_e8"].as_i64() == Some(mr_before),
        &format!("M4Manual stepper auto-flush must sweep 50% VL & preserve F1/5={mr_before}: {m4m_after}"),
    )?;

    // Toggle back to OFF (0)
    write_cmd_atomic(
        &cmd_dir,
        "04_set_off",
        r#"{"cmd_id":"104","op":"set_target","arm":"M4Manual","tier":"Tier200","target_bps":0}"#,
    )?;
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let st_off = read_json_value(&live_path)?;
    let m4m_off = st_off["portfolios"]
        .as_array()
        .ok_or("p")?
        .iter()
        .find(|p| p["arm"] == "M4Manual")
        .ok_or("m4m")?;
    check(
        m4m_off["target_bps"] == 0
            && m4m_off["cycles_completed"] == 1
            && m4m_off["cycle_flush"]["cycle_state"] == "MANUAL",
        "OFF must restore MANUAL keeping cycle count",
    )?;

    let evs = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    check(
        evs.iter().any(|e| {
            e["event_type"] == "manual_command_rejected" && e["reason"] == "arm_not_manual"
        }),
        "expected arm_not_manual reject",
    )?;
    check(
        evs.iter().any(|e| {
            e["event_type"] == "manual_command_rejected" && e["reason"] == "target_bps_out_of_range"
        }),
        "expected range reject",
    )?;
    check(
        evs.iter().any(|e| {
            e["event_type"] == "manual_command_ack"
                && e["action"] == "SetManualTarget"
                && e["target_bps_after"] == 150
        }),
        "expected SetManualTarget ack",
    )?;
    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "stepper test drift != 0",
    )
}

#[test]
fn test_3_global_drain_mode_cancels_entries_keeps_zombies_and_resumes() -> TestResult {
    let dir = TempDirGuard::new("global_drain")?;
    let cmd_dir = dir.0.join("cmds");
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier100()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Invalid boolean must be rejected without enabling drain
    write_cmd_atomic(
        &cmd_dir,
        "00_bad_bool",
        r#"{"cmd_id":"200","op":"set_global_drain","enabled":"true"}"#,
    )?;

    // Open SOLUSDT position across active arms, and leave an unfilled resting entry on AAVEUSDT
    let mut t = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t = ((t / MIN) + 2) * MIN;
    t = trigger_signal_only(&mut run, t, "AAVEUSDT", Side::Long, 100 * E8, 100_000)?;
    let open_before = read_json_value(&live_path)?["total_open_positions"]
        .as_u64()
        .unwrap_or(0);
    check(
        open_before > 0,
        "expected open SOLUSDT positions before drain",
    )?;

    // Activate global MODE-DRAIN
    write_cmd_atomic(
        &cmd_dir,
        "01_drain_on",
        r#"{"cmd_id":"201","op":"set_global_drain","enabled":true}"#,
    )?;
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Attempt to fill resting AAVEUSDT entry + inject new AVAXUSDT signal -> MUST NOT open anything
    run.process_event(&ev_trade(
        t + 50 * MS,
        "AAVEUSDT",
        Side::Short,
        100 * E8,
        10_000 * E8,
    ))?;
    t = ((t / MIN) + 2) * MIN;
    t = open_pos_causal(
        &mut run,
        t,
        "AVAXUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;

    let lm_drain = read_json_value(&live_path)?;
    check(
        lm_drain["global_drain_mode"] == true
            && lm_drain["total_open_positions"].as_u64() == Some(open_before)
            && lm_drain["global_max_abs_drift_e8"] == 0,
        &format!(
            "MODE-DRAIN must freeze new entries & keep exact zombies {open_before}: {lm_drain}"
        ),
    )?;

    // Existing SOLUSDT zombies still exit naturally via TakeProfitSv!
    let tp_px = 100 * E8 + (100 * E8 * 17) / 10_000;
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        tp_px - 100_000,
        tp_px + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_obbo(t, "SOLUSDT", tp_px, tp_px + 100_000))?;
    run.process_event(&ev_trade(
        t + 10 * MS,
        "SOLUSDT",
        Side::Long,
        tp_px + 100_000,
        50_000 * E8,
    ))?;
    t = ((t / MIN) + 2) * MIN;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let latest_zero = read_json_value(&dir.0.join("latest_state.json"))?;
    let lm_zero = read_json_value(&live_path)?;
    check(
        latest_zero["global_drain_mode"] == true
            && latest_zero["total_open_positions"] == 0
            && lm_zero["total_open_positions"] == 0
            && lm_zero["global_max_abs_drift_e8"] == 0,
        "zombies must drain naturally down to 0 open positions under MODE-DRAIN",
    )?;

    // Disable MODE-DRAIN -> entries resume cleanly
    write_cmd_atomic(
        &cmd_dir,
        "02_drain_off",
        r#"{"cmd_id":"202","op":"set_global_drain","enabled":false}"#,
    )?;
    t += 2 * SEC;
    t = open_pos_causal(
        &mut run,
        t,
        "AVAXUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t = ((t / MIN) + 2) * MIN;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let lm_resumed = read_json_value(&live_path)?;
    check(
        lm_resumed["global_drain_mode"] == false
            && lm_resumed["total_open_positions"].as_u64().unwrap_or(0) > 0,
        "disabling MODE-DRAIN must resume entries",
    )?;

    let m3r_evs = read_jsonl_values(&dir.0.join("M3_Ref").join("events.jsonl"))?;
    check(
        m3r_evs.iter().any(|e| {
            e["event_type"] == "global_drain_mode_changed"
                && e["enabled"] == true
                && e["pending_entries_cancelled"].as_u64().unwrap_or(0) > 0
        }),
        "expected global_drain_mode_changed with pending_entries_cancelled > 0",
    )?;
    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "global drain drift != 0",
    )
}
