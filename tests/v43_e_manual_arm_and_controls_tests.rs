#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use vortex_alfa::application::ablation_bg01_tracker::Bg01ArmTray;
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_manual_state::{
    ManualCmdDedupRing, ManualCooldownTable, ManualCycleController, ManualCycleState,
    MANUAL_COOLDOWN_NS, MANUAL_POLL_INTERVAL_NS,
};
use vortex_alfa::application::ablation_runner::{AblationRunner, AblationSummary, M_CUM_REF};
use vortex_alfa::application::ablation_vault_types::{
    VaultLatestState, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::universes::{
    all_v43_tradeable_union, M3_11, M5_HEAVY_17, ORACLE_SYMBOL, UNIVERSE_18,
};
use vortex_alfa::domain::arms::{active_arm_registry, policy_for, SymbolMask, ACTIVE_ARMS};
use vortex_alfa::domain::cycle_flush::{CycleFlushVariant, CyclePhase};
use vortex_alfa::domain::signals::ablation_signals::SignalEngine;
use vortex_alfa::domain::signals::ablation_types::{ArmId, CapitalTier, ExitReason, LiveEvent};
use vortex_alfa::domain::stats::t_crit_holm;
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;

const _: () = assert!(size_of::<ManualCycleState>() == 128);
const _: () = assert!(size_of::<ManualCooldownTable>() == 1024);
const _: () = assert!(size_of::<ManualCmdDedupRing>() == 2088);
const _: () = assert!(size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680);
const _: () = assert!(MANUAL_COOLDOWN_NS == 1_800_000_000_000);
const _: () = assert!(MANUAL_POLL_INTERVAL_NS == 1_000_000_000);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43e_{tag}_{}_{seq}", std::process::id()));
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

fn read_jsonl_values(path: &Path) -> Result<Vec<serde_json::Value>, Box<dyn Error>> {
    if !path.is_file() {
        return Ok(Vec::new());
    }
    fs::read_to_string(path)?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<serde_json::Value>(l).map_err(Into::into))
        .collect()
}

fn read_vault_trades(
    vault_dir: &Path,
    vdir: &str,
) -> Result<Vec<VaultTradeRecord>, Box<dyn Error>> {
    fs::read_to_string(vault_dir.join(vdir).join("trades.jsonl"))?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<VaultTradeRecord>(l).map_err(Into::into))
        .collect()
}

#[test]
fn test_1_matrix_16x4_24_syms_mcum344_tcrit41806_29_diffs_zero_drift() -> TestResult {
    let reg = active_arm_registry();
    check(
        ArmId::COUNT == 16 && ArmId::ALL.len() == 16 && ACTIVE_ARMS.len() == 16 && reg.len() == 16,
        "canonical matrix must expose exactly 16 arms",
    )?;
    let expected_order = [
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
        ArmId::ALL == expected_order,
        "canonical M3->M5->M4 order mismatch",
    )?;
    check(M_CUM_REF == 344, "M_CUM_REF must equal 344")?;
    let tc = t_crit_holm(M_CUM_REF)?;
    check(
        (tc - 4.1806).abs() < 0.0002,
        &format!("t_crit_holm(344) mismatch: {tc}"),
    )?;

    let union = all_v43_tradeable_union();
    let mut syms_24: BTreeSet<&str> = union.iter().copied().collect();
    syms_24.insert(ORACLE_SYMBOL);
    check(
        CapitalTier::ALL.len() == 4
            && syms_24.len() == 24
            && M3_11.len() == 11
            && M5_HEAVY_17.len() == 17
            && UNIVERSE_18.len() == 18,
        "universe/tier dimensions mismatch",
    )?;

    let dir = TempDirGuard::new("matrix_14x4")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, 100)?;
    let _t = push_long_tp_win(&mut run, 10 * SEC, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    let summary: AblationSummary = run.finish(0)?;
    let sum_all: VaultSummaryAll =
        serde_json::from_str(&fs::read_to_string(dir.0.join("summary_all.json"))?)?;
    check(
        summary.m_cum_ref == 344
            && summary.specs_loaded == 24
            && summary.portfolios.len() == 64
            && sum_all.arm_vaults.len() == 16
            && summary.global_max_abs_drift_e8 == 0
            && sum_all.global_max_abs_drift_e8 == 0,
        "16x4=64 / M_CUM_REF=344 / 16 vaults / zero drift mismatch",
    )?;
    let diff_lens = [
        summary.m3_v2_minus_m3_ref.len(),
        summary.m3_v3_minus_m3_ref.len(),
        summary.m3_v3_minus_m3_v2.len(),
        summary.m3_t01_minus_m3_ref.len(),
        summary.m3_t01_minus_m3_v3.len(),
        summary.m3_manual_minus_m3_ref.len(),
        summary.m3_manual_minus_m3_v2.len(),
        summary.m5_heavy_v2_minus_m5_heavy_ref.len(),
        summary.m5_heavy_v3_minus_m5_heavy_ref.len(),
        summary.m5_heavy_v3_minus_m5_heavy_v2.len(),
        summary.m5_heavy_t01_minus_m5_heavy_ref.len(),
        summary.m5_heavy_t01_minus_m5_heavy_v3.len(),
        summary.m5_manual_minus_m5_heavy_ref.len(),
        summary.m5_manual_minus_m5_heavy_v2.len(),
        summary.m5_heavy_v2_minus_m3_v2.len(),
        summary.m5_heavy_v3_minus_m3_v3.len(),
        summary.m5_heavy_ref_minus_m3_ref.len(),
        summary.m4_fortress_v3_minus_m4_ref.len(),
        summary.m4_v3_minus_m4_ref.len(),
        summary.m4_v4_minus_m4_ref.len(),
        summary.m4_t01_minus_m4_ref.len(),
        summary.m4_t01_minus_m4_v3.len(),
        summary.m4_v3_minus_m4_fortress_v3.len(),
        summary.m4_v4_minus_m4_fortress_v3.len(),
        summary.m4_v4_minus_m4_v3.len(),
        summary.m4_manual_minus_m4_ref.len(),
        summary.m4_manual_minus_m4_fortress_v3.len(),
        summary.m4_ref_minus_m3_ref.len(),
        summary.m4_fortress_v3_minus_m3_v2.len(),
    ];
    check(
        diff_lens.len() == 29 && diff_lens.iter().all(|&n| n == 4),
        "all 29 causal diffs (116 tuples) must populate",
    )?;
    let raw_sum = fs::read_to_string(dir.0.join("summary_all.json"))?;
    for tok in ["M1", "CycleV1", "CycleV3", "CycleFlushV3"] {
        check(!raw_sum.contains(tok), &format!("purged token {tok} found"))?;
    }
    Ok(())
}

#[test]
fn test_2_m4_manual_policy_a24_exp05_no_auto_cycle_target_or_l2() -> TestResult {
    let pol = policy_for(ArmId::M4Manual);
    check(
        pol.spec().name == "M4_MANUAL"
            && pol.vault_dir_name() == "M4_Manual"
            && pol.allowed_symbols() == UNIVERSE_18
            && pol.symbol_mask() == SymbolMask::from_count(18)
            && pol.uses_storm_shield_a24()
            && pol.uses_dir_drift_exp05()
            && pol.stub_hyper_cap_wop_scaled() == Some(120_000)
            && pol.max_entry_sigma_60s_bps() == Some(120.0)
            && pol.cycle_flush_variant().is_none()
            && pol
                .target_cycle_bps_for_tier(CapitalTier::tier200())
                .is_none()
            && !pol.uses_emergency_pruning_2a_2b()
            && !pol.uses_treasury_option_a_plus()
            && pol.is_manual_arm(),
        "M4Manual policy flags mismatch",
    )?;

    let dir = TempDirGuard::new("m4manual_no_auto")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier100()]);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Drive >+3.5% realized gain via TP wins across SOLUSDT/LTCUSDT/EDENUSDT AND elapse 26h -> FortressV3/TargetV3 auto-flush, M4Manual NEVER!
    let mut t = 10 * SEC;
    for _ in 0..30_i64 {
        for sym in ["SOLUSDT", "LTCUSDT", "EDENUSDT"] {
            t = push_long_tp_win(&mut run, t + 15 * SEC, sym, 100 * E8, 100_000, 1_000 * E8)?;
        }
    }
    let t26 = t + 26 * 3_600 * SEC;
    for (i, sym) in ["SOLUSDT", "LTCUSDT", "EDENUSDT"].iter().enumerate() {
        run.process_event(&ev_book(
            t26 + (i as i64) * SEC,
            sym,
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }
    run.process_event(&ev_book(
        t26 + 5 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let sum: AblationSummary = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_2 drift != 0")?;

    let f3_evs = read_jsonl_values(&dir.0.join("M4_FortressV3").join("events.jsonl"))?;
    let v3_evs = read_jsonl_values(&dir.0.join("M4_TargetV3").join("events.jsonl"))?;
    let man_evs = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    check(
        f3_evs.iter().any(|e| e["event_type"] == "cycle_flush")
            && v3_evs.iter().any(|e| e["event_type"] == "cycle_flush")
            && !man_evs.iter().any(|e| e["event_type"] == "cycle_flush"),
        "FortressV3 & TargetV3 must auto-flush on 26h / +3.8%, while M4Manual emits ZERO auto cycle_flush",
    )?;
    Ok(())
}

#[test]
fn test_3_manual_position_close_1a1_taker_30m_cooldown_and_immediate_flush() -> TestResult {
    let dir = TempDirGuard::new("man_pos_close")?;
    let cmd_dir = dir.0.join("cmds");
    let mut run =
        AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier100(), CapitalTier::tier200()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    seed_24_specs_and_books(&mut run, 100)?;

    let t1 = open_pos_causal(
        &mut run,
        10 * SEC,
        "AAVEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let t2 = open_pos_causal(
        &mut run,
        t1 + 15 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;

    // Move AAVEUSDT to exact Taker BBO bid=$101.00 and enqueue ManualPositionClose on (M4Manual, Tier200)
    let t_bbo = t2 + 10 * SEC;
    run.process_event(&ev_book(
        t_bbo,
        "AAVEUSDT",
        101 * E8,
        101 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    write_cmd_atomic(
        &cmd_dir,
        "cmd_pos_1",
        r#"{"cmd_id":"pos-1","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"AAVEUSDT","side":"Long","trade_id":1}"#,
    )?;
    let cmd_file = cmd_dir.join("cmd_pos_1.json");
    let t_cmd = t_bbo + 2 * SEC;
    // Notice t_cmd is NOT required to be on a 60s pulse boundary: manual ack MUST flush latest_state.json immediately
    run.process_event(&ev_book(
        t_cmd,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    check(
        !cmd_file.exists(),
        "command file must be deleted immediately after execution",
    )?;

    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    check(
        !latest.open_positions.iter().any(|p| p.arm == ArmId::M4Manual && p.tier == CapitalTier::tier200() && p.symbol == "AAVEUSDT")
            && latest.open_positions.iter().any(|p| p.arm == ArmId::M4Manual && p.tier == CapitalTier::tier200() && p.symbol == "SOLUSDT")
            && latest.open_positions.iter().any(|p| p.arm == ArmId::M4Manual && p.tier == CapitalTier::tier100() && p.symbol == "AAVEUSDT")
            && latest.open_positions.iter().any(|p| p.arm == ArmId::M4FortressV3 && p.tier == CapitalTier::tier200() && p.symbol == "AAVEUSDT"),
        "ManualPositionClose must close ONLY AAVEUSDT in (M4Manual, Tier200) and immediately flush latest_state.json",
    )?;

    // Reset AAVEUSDT BBO back to $100; attempt re-entry at t_cmd + 60s (blocked by 30m cooldown on Tier200 only!)
    let t_60 = t_cmd + 60 * SEC;
    let t_after_60 = open_pos_causal(
        &mut run,
        t_60,
        "AAVEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let _t_uni = open_pos_causal(
        &mut run,
        t_after_60 + 15 * SEC,
        "UNIUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let p_chk = run
        .process_event(&ev_book(
            t_after_60 + 90 * SEC,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?
        .ok_or("expected 60s pulse after cooldown attempt")?;
    check(
        !p_chk.open_positions.iter().any(|p| {
            p.arm == ArmId::M4Manual && p.tier == CapitalTier::tier200() && p.symbol == "AAVEUSDT"
        }) && p_chk.open_positions.iter().any(|p| {
            p.arm == ArmId::M4Manual && p.tier == CapitalTier::tier200() && p.symbol == "UNIUSDT"
        }),
        "(AAVEUSDT, Long) must be blocked at t+60s while UNIUSDT Long succeeds",
    )?;

    // At t_cmd + 1801s (> 30 min = 1800s): (AAVEUSDT, Long) entry MUST succeed again!
    let t_1801 = t_cmd + 1801 * SEC;
    let _t_ok = open_pos_causal(
        &mut run,
        t_1801,
        "AAVEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let sum: AblationSummary = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_3 drift != 0")?;

    let trs = read_vault_trades(&dir.0, "M4_Manual")?;
    let man_close = trs
        .iter()
        .find(|tr| {
            tr.tier == CapitalTier::tier200()
                && tr.symbol == "AAVEUSDT"
                && tr.exit_reason == ExitReason::ManualPositionClose
        })
        .ok_or("missing ManualPositionClose trade")?;
    check(
        man_close.exit_px_e8 == 101 * E8
            && man_close.exit_queue_wait_ms == 0
            && man_close.fee_out_e8 > 0
            && man_close.drift_e8 == 0,
        "ManualPositionClose Taker BBO/fee/queue_wait invariants mismatch",
    )?;
    check(
        trs.iter().any(|tr| {
            tr.tier == CapitalTier::tier200()
                && tr.symbol == "AAVEUSDT"
                && tr.exit_reason == ExitReason::EndOfStreamMtm
        }),
        "re-entered AAVEUSDT Long after 1801s cooldown must stay open until EndOfStreamMtm",
    )?;

    let evs = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    check(
        evs.iter().any(|e| {
            e["event_type"] == "manual_command_ack"
                && e["cmd_id"] == "pos-1"
                && e["closed_count"] == 1
                && e["cooldown_until_ns"] == t_cmd + MANUAL_COOLDOWN_NS
        }),
        "missing manual_command_ack for pos-1 with exact 30m cooldown",
    )?;
    Ok(())
}

#[test]
fn test_4_manual_cycle_flush_closes_all_carveout_net5050_and_h0_guard() -> TestResult {
    // Part A: Carve-Out + NET_50_50 + W_op <= W_0 => 0% vault transfer guard
    let tier = CapitalTier::tier200();
    let w0 = tier.initial_wallet_e8();
    let mut ledger = PortfolioLedger::new(ArmId::M4Manual, tier);
    let mut ctrl = ManualCycleController::new(w0);
    let mut books = BTreeMap::new();
    books.insert("SOLUSDT".into(), (100 * E8, 100 * E8 + 100_000));
    let sig_eng = SignalEngine::default();
    ctrl.state.liq_debt_e8 = 5 * E8_128;
    ledger.wallet_e8 += 12 * E8_128; // exact +$12 gain above W0=$200
    ledger.cumulative_gross_pnl_e8 += 12 * E8_128;
    let (ev1, _) = ctrl.close_all_and_flush(
        (10 * SEC, 10 * SEC),
        &mut ledger,
        &books,
        &sig_eng,
        |_, _| Ok(()),
    )?;
    // Gain=$12 - Debt=$5 = $7 -> 50% Vault ($3.50), 50% Retained ($3.50) -> W_op=$208.50
    check(
        ev1.variant == CycleFlushVariant::Manual
            && ev1.debt_paid_e8 == 5 * E8_128
            && ev1.vault_transfer_e8 == 350_000_000
            && ev1.op_wallet_after_e8 == w0 + 850_000_000
            && ctrl.state.cycle_start_w_op_e8 == ev1.op_wallet_after_e8
            && ctrl.state.cycles_completed == 1
            && ev1.drift_e8 == 0,
        "Part A Carve-Out + NET_50_50 exact i128 math mismatch",
    )?;
    // W_op <= W_0 guard: drop wallet below W_0, no vault sweep allowed, cycle_start_w_op_e8 resets to W_0
    ledger.wallet_e8 = w0 - 5 * E8_128;
    ledger.cumulative_gross_pnl_e8 -= 1_350_000_000; // $208.50 -> $195.00 preserves zero drift
    let (ev2, _) = ctrl.close_all_and_flush(
        (20 * SEC, 20 * SEC),
        &mut ledger,
        &books,
        &sig_eng,
        |_, _| Ok(()),
    )?;
    check(
        ev2.vault_transfer_e8 == 0
            && ctrl.state.cycle_start_w_op_e8 == w0
            && ev2.cycle_num == 2
            && ev2.drift_e8 == 0,
        "W_op <= W_0 guard failed",
    )?;

    // Part B: Full E2E runner ManualCycleFlush closing 2 open positions + cancelling resting FIFO order
    let dir = TempDirGuard::new("man_cyc_flush")?;
    let cmd_dir = dir.0.join("cmds");
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    seed_24_specs_and_books(&mut run, 100)?;

    let mut t = 10 * SEC;
    for _ in 0..3 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    t = open_pos_causal(
        &mut run,
        t + 15 * SEC,
        "AAVEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t = open_pos_causal(
        &mut run,
        t + 15 * SEC,
        "ADAUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    // Resting unfilled entry order on LINKUSDT
    for ev in [
        ev_obbo(t + 2 * SEC, "LINKUSDT", 100 * E8, 100 * E8 + 100_000),
        ev_book(
            t + 2 * SEC,
            "LINKUSDT",
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ),
        ev_obbo(
            t + 5 * SEC,
            "LINKUSDT",
            100_400_000 * 100,
            100_500_000 * 100,
        ),
        ev_otrade(
            t + 5 * SEC + 5 * MS,
            "LINKUSDT",
            Side::Long,
            100_400_000 * 100,
            500 * E8,
        ),
    ] {
        run.process_event(&ev)?;
    }

    write_cmd_atomic(
        &cmd_dir,
        "cmd_cyc_1",
        r#"{"cmd_id":"cyc-1","arm":"M4Manual","tier":"Tier200","action":"ManualCycleFlush"}"#,
    )?;
    let t_cmd = t + 7 * SEC;
    run.process_event(&ev_book(
        t_cmd,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Push a huge sell trade on LINKUSDT right after flush -> MUST NOT fill because flush cancelled resting FIFO orders!
    run.process_event(&ev_trade(
        t_cmd + SEC,
        "LINKUSDT",
        Side::Short,
        100 * E8,
        10_000 * E8,
    ))?;

    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let man_snap = latest
        .snapshots
        .iter()
        .find(|s| s.arm == ArmId::M4Manual && s.tier == CapitalTier::tier200())
        .ok_or("missing M4Manual Tier200 snap")?;
    let cf = man_snap
        .cycle_flush
        .as_ref()
        .ok_or("missing cycle_flush telemetry")?;
    check(
        !cmd_dir.join("cmd_cyc_1.json").exists()
            && man_snap.active_slots == 0
            && man_snap.unrealized_pnl_e8 == 0
            && cf.variant == CycleFlushVariant::Manual
            && cf.cycle_state == CyclePhase::Manual.as_str()
            && cf.cycles_completed == 1
            && cf.cycle_op_gain_e8 == 0
            && cf.cycle_start_w_op_e8 == man_snap.wallet_e8
            && !latest
                .open_positions
                .iter()
                .any(|p| p.arm == ArmId::M4Manual && p.tier == CapitalTier::tier200()),
        "ManualCycleFlush post-state invariants mismatch",
    )?;

    let sum: AblationSummary = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_4 drift != 0")?;

    let trs = read_vault_trades(&dir.0, "M4_Manual")?;
    let cyc_closed: BTreeSet<String> = trs
        .iter()
        .filter(|tr| tr.exit_reason == ExitReason::ManualCycleFlush)
        .map(|tr| tr.symbol.clone())
        .collect();
    check(
        cyc_closed.contains("AAVEUSDT")
            && cyc_closed.contains("ADAUSDT")
            && !cyc_closed.contains("LINKUSDT"),
        "ManualCycleFlush must close AAVEUSDT+ADAUSDT and cancel resting LINKUSDT order",
    )?;
    let evs = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    check(
        evs.iter().any(|e| {
            e["event_type"] == "cycle_flush" && e["variant"] == "Manual" && e["drift_e8"] == 0
        }) && evs.iter().any(|e| {
            e["event_type"] == "manual_command_ack"
                && e["cmd_id"] == "cyc-1"
                && e["cycles_completed"] == 1
                && e["closed_count"] == 2
        }),
        "missing cycle_flush(Manual) or manual_command_ack(ManualCycleFlush)",
    )?;
    Ok(())
}

#[test]
fn test_5_hard_lock_rejections_and_duplicate_cmd_id_idempotency() -> TestResult {
    let dir = TempDirGuard::new("man_hard_lock")?;
    let cmd_dir = dir.0.join("cmds");
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    seed_24_specs_and_books(&mut run, 100)?;
    let t = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;

    write_cmd_atomic(
        &cmd_dir,
        "01_m3",
        r#"{"cmd_id":"r1","arm":"M3CycleV2","tier":"Tier200","action":"ManualCycleFlush"}"#,
    )?;
    write_cmd_atomic(
        &cmd_dir,
        "02_m4v3",
        r#"{"cmd_id":"r2","arm":"M4TargetV3","tier":"Tier200","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Long"}"#,
    )?;
    write_cmd_atomic(
        &cmd_dir,
        "03_nosym",
        r#"{"cmd_id":"r3","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"ETHUSDT","side":"Long"}"#,
    )?;
    write_cmd_atomic(
        &cmd_dir,
        "04_side",
        r#"{"cmd_id":"r4","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Short"}"#,
    )?;
    write_cmd_atomic(&cmd_dir, "05_bad", "{not_json")?;
    run.process_event(&ev_book(
        t + SEC,
        "SOLUSDT",
        101 * E8,
        101 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    write_cmd_atomic(
        &cmd_dir,
        "06_ok",
        r#"{"cmd_id":"idem-42","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Long"}"#,
    )?;
    write_cmd_atomic(
        &cmd_dir,
        "07_dup",
        r#"{"cmd_id":"idem-42","arm":"M4Manual","tier":"Tier200","action":"ManualCycleFlush"}"#,
    )?;

    run.process_event(&ev_book(
        t + 2 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let remaining = fs::read_dir(&cmd_dir)?.filter_map(Result::ok).count();
    check(
        remaining == 0,
        "all command files (valid+rejected) must be deleted after consumption",
    )?;

    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    // M3CycleV2 and M4TargetV3 MUST still hold SOLUSDT open and ZERO manual cycles!
    for auto_arm in [ArmId::M3CycleV2, ArmId::M4TargetV3] {
        check(
            latest
                .open_positions
                .iter()
                .any(|p| p.arm == auto_arm && p.symbol == "SOLUSDT"),
            &format!("{auto_arm:?}: automatic arm mutated by rejected manual command"),
        )?;
    }
    let sum: AblationSummary = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "test_5 drift != 0")?;

    let evs = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    let reasons: BTreeSet<String> = evs
        .iter()
        .filter(|e| e["event_type"] == "manual_command_rejected")
        .filter_map(|e| e["reason"].as_str().map(str::to_owned))
        .collect();
    for expected in [
        "arm_not_manual",
        "position_not_found",
        "side_mismatch",
        "malformed_json",
        "duplicate_cmd_id",
    ] {
        check(
            reasons.contains(expected),
            &format!("missing reject reason {expected}: {reasons:?}"),
        )?;
    }
    let man_cf_cnt = evs
        .iter()
        .filter(|e| e["event_type"] == "cycle_flush")
        .count();
    check(
        man_cf_cnt == 0,
        "duplicate cmd_id idem-42 must NOT execute ManualCycleFlush",
    )?;
    Ok(())
}

#[test]
fn test_6_bg01_16_arms_tier100_and_manual_size_of_invariants() -> TestResult {
    check(
        size_of::<ManualCycleState>() == 128
            && size_of::<ManualCooldownTable>() == 1024
            && size_of::<ManualCmdDedupRing>() == 2088
            && size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680,
        "V4.3-I struct size invariants failed",
    )?;
    let dir = TempDirGuard::new("bg01_11arms")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&dir.0, false)?;
    seed_24_specs_and_books(&mut run, 100)?;
    let t_tp = push_long_tp_win(&mut run, 10 * SEC, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    let hit_px = 100_450_000 * 100;
    run.process_event(&ev_book(
        t_tp + 25 * SEC,
        "SOLUSDT",
        hit_px,
        hit_px + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let sum: AblationSummary = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "BG-01 11-arm drift != 0")?;

    for arm in ArmId::ALL {
        let vdir = policy_for(arm).vault_dir_name();
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let bg01_evs: Vec<_> = evs
            .iter()
            .filter(|e| e["event_type"] == "post_tp_first_hit_60s")
            .collect();
        check(
            bg01_evs.len() == 1 && bg01_evs[0]["tier"] == "Tier100",
            &format!(
                "{vdir}: expected exactly 1 Tier100 BG-01 event, got {}",
                bg01_evs.len()
            ),
        )?;
    }
    Ok(())
}
