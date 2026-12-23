#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::{json, Value};
use vortex_alfa::application::ablation_bg01_tracker::Bg01ArmTray;
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_manual_reserve::ManualReserveState;
use vortex_alfa::application::ablation_manual_state::{ManualCycleController, MANUAL_COOLDOWN_NS};
use vortex_alfa::application::ablation_runner::{AblationRunner, AblationSummary, M_CUM_REF};
use vortex_alfa::application::ablation_vault_types::{
    VaultEventRecord, VaultLatestState, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::m2_steroids_core::HYPER1200_CAP_WOP_SCALED;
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
const MIN: i64 = 60 * SEC;

const _: () = assert!(ArmId::COUNT == 16);
const _: () = assert!(ArmId::MANUAL_COUNT == 3);
const _: () = assert!(size_of::<Bg01ArmTray>() <= 20_480);
const _: () = assert!(size_of::<[Bg01ArmTray; 16]>() <= 327_680);
const _: () = assert!(size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680);
const _: () = assert!(size_of::<ManualReserveState>() == 64);
const _: () = assert!(size_of::<[[ManualReserveState; 4]; 3]>() == 768);
const _: () = assert!(size_of::<[[ManualReserveState; 4]; ArmId::MANUAL_COUNT]>() == 768);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43i_{tag}_{}_{seq}", std::process::id()));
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

fn tick_oracle(run: &mut AblationRunner, t: i64) -> TestResult {
    let _ = run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    Ok(())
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

fn read_vault_trades(
    vault_dir: &Path,
    vdir: &str,
) -> Result<Vec<VaultTradeRecord>, Box<dyn Error>> {
    let path = vault_dir.join(vdir).join("trades.jsonl");
    if !path.is_file() {
        return Ok(Vec::new());
    }
    fs::read_to_string(path)?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<VaultTradeRecord>(l).map_err(Into::into))
        .collect()
}

fn find_lm_port<'a>(lm: &'a Value, arm: &str, tier: &str) -> Result<&'a Value, Box<dyn Error>> {
    lm["portfolios"]
        .as_array()
        .ok_or("live_matrix missing portfolios array")?
        .iter()
        .find(|p| p["arm"] == arm && p["tier"] == tier)
        .ok_or_else(|| format!("missing live_matrix portfolio {arm}/{tier}").into())
}

#[test]
fn test_1_canonical_16x4_matrix_option_a_defenses_mcum344_tcrit41806_29_diffs() -> TestResult {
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
    let reg = active_arm_registry();
    let active_ids: Vec<ArmId> = ACTIVE_ARMS.iter().map(|p| p.spec().id).collect();
    let reg_ids: Vec<ArmId> = reg.iter().map(|p| p.spec().id).collect();
    check(
        ArmId::COUNT == 16
            && ACTIVE_ARMS.len() == 16
            && reg.len() == 16
            && ArmId::ALL == expected_order
            && active_ids == expected_order
            && reg_ids == expected_order
            && ArmId::MANUAL_COUNT == 3
            && ArmId::MANUAL_ALL == [ArmId::M3Manual, ArmId::M5Manual, ArmId::M4Manual],
        "canonical 16-arm M3(5)->M5(5)->M4(6) order or MANUAL_ALL mismatch",
    )?;

    // Exact slot indices & literals for all 3 manual arms
    for (slot, arm, lit_dbg, lit_upper, lit_dir, manual_slot) in [
        (
            4usize,
            ArmId::M3Manual,
            "M3Manual",
            "M3_MANUAL",
            "M3_Manual",
            0usize,
        ),
        (
            9usize,
            ArmId::M5Manual,
            "M5Manual",
            "M5_MANUAL",
            "M5_Manual",
            1usize,
        ),
        (
            15usize,
            ArmId::M4Manual,
            "M4Manual",
            "M4_MANUAL",
            "M4_Manual",
            2usize,
        ),
    ] {
        let pol = policy_for(arm);
        let serde_lit = serde_json::to_string(&arm)?;
        check(
            ArmId::ALL[slot] == arm
                && ACTIVE_ARMS[slot].spec().id == arm
                && format!("{arm:?}") == lit_dbg
                && serde_lit == format!("\"{lit_dbg}\"")
                && arm.as_str() == lit_upper
                && pol.spec().name == lit_upper
                && pol.vault_dir_name() == lit_dir
                && arm.is_manual()
                && pol.is_manual_arm()
                && arm.manual_slot() == Some(manual_slot)
                && ArmId::from_manual_name(lit_dbg) == Some(arm),
            &format!("manual arm slot {slot} ({lit_dbg}) literal/slot mismatch"),
        )?;
    }

    // Exact Option A defenses on M3Manual (M3_11) and M5Manual (M5_HEAVY_17), plus M4Manual unchanged
    for (arm, exp_syms, exp_a24, exp_drift) in [
        (ArmId::M3Manual, M3_11.as_slice(), false, false),
        (ArmId::M5Manual, M5_HEAVY_17.as_slice(), false, false),
        (ArmId::M4Manual, UNIVERSE_18.as_slice(), true, true),
    ] {
        let p = policy_for(arm);
        check(
            p.allowed_symbols() == exp_syms
                && p.symbol_mask() == SymbolMask::from_count(exp_syms.len())
                && p.max_entry_sigma_60s_bps() == Some(120.0)
                && p.stub_hyper_cap_wop_scaled() == Some(HYPER1200_CAP_WOP_SCALED)
                && p.uses_surgical_pruning_v13()
                && p.uses_storm_shield_a24() == exp_a24
                && p.uses_dir_drift_exp05() == exp_drift
                && p.cycle_flush_variant().is_none()
                && CapitalTier::ALL
                    .iter()
                    .all(|&t| p.target_cycle_bps_for_tier(t).is_none())
                && !p.uses_emergency_pruning_2a_2b()
                && !p.uses_treasury_option_a_plus()
                && p.is_manual_arm()
                && p.funding_indexed_tp()
                && p.cancel_resting_entry_on_close(),
            &format!("{arm:?}: exact defense flags mismatch"),
        )?;
    }

    // All 13 autonomous arms strictly non-manual
    let auto_arms: Vec<ArmId> = ArmId::ALL.into_iter().filter(|a| !a.is_manual()).collect();
    check(auto_arms.len() == 13, "expected exactly 13 autonomous arms")?;
    for arm in auto_arms {
        let p = policy_for(arm);
        check(
            !p.is_manual_arm()
                && arm.manual_slot().is_none()
                && ArmId::from_manual_name(&format!("{arm:?}")).is_none(),
            &format!("autonomous arm {arm:?} must not be manual"),
        )?;
    }

    // M_CUM_REF == 344 and t_crit_holm(344) rounds to 4.1806
    check(M_CUM_REF == 344, "M_CUM_REF must equal 344")?;
    let tc = t_crit_holm(M_CUM_REF)?;
    let tc_rounded = (tc * 10_000.0).round() / 10_000.0;
    check(
        (tc_rounded - 4.1806).abs() < 1e-12,
        &format!("t_crit_holm(344) rounded to 4dp must be 4.1806, got {tc} ({tc_rounded})"),
    )?;

    // Full 16x4 = 64 E2E across all 3 universes (SOLUSDT=shared, LTCUSDT=M5-only, EDENUSDT=M4-only)
    let dir = TempDirGuard::new("matrix_16x4")?;
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;
    let mut t = 10 * SEC;
    for sym in ["SOLUSDT", "LTCUSDT", "EDENUSDT"] {
        t = push_long_tp_win(&mut run, t, sym, 100 * E8, 100_000, 1_000 * E8)?;
    }
    let summary: AblationSummary = run.finish(0)?;
    let sum_all: VaultSummaryAll =
        serde_json::from_str(&fs::read_to_string(dir.0.join("summary_all.json"))?)?;
    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let lm = read_json_value(&live_path)?;

    check(
        summary.m_cum_ref == 344
            && summary.specs_loaded == 24
            && summary.portfolios.len() == 64
            && sum_all.arm_vaults.len() == 16
            && latest.snapshots.len() == 64
            && lm["m_cum_ref"] == 344
            && lm["portfolios"].as_array().map(Vec::len) == Some(64)
            && summary.global_max_abs_drift_e8 == 0
            && sum_all.global_max_abs_drift_e8 == 0
            && latest.global_max_abs_drift_e8 == 0
            && lm["global_max_abs_drift_e8"] == 0,
        "16x4=64 summary / vault / latest_state / live_matrix contract failed",
    )?;
    let lm_tc = lm["t_crit_ref"].as_f64().ok_or("lm t_crit_ref")?;
    check(
        (lm_tc - 4.1806).abs() < 1e-9,
        &format!("live_matrix t_crit_ref mismatch: {lm_tc}"),
    )?;

    // Universe isolation across the 3 manual vaults
    let m3_syms: BTreeSet<String> = read_vault_trades(&dir.0, "M3_Manual")?
        .into_iter()
        .map(|tr| tr.symbol)
        .collect();
    let m5_syms: BTreeSet<String> = read_vault_trades(&dir.0, "M5_Manual")?
        .into_iter()
        .map(|tr| tr.symbol)
        .collect();
    let m4_syms: BTreeSet<String> = read_vault_trades(&dir.0, "M4_Manual")?
        .into_iter()
        .map(|tr| tr.symbol)
        .collect();
    check(
        m3_syms.contains("SOLUSDT")
            && !m3_syms.contains("LTCUSDT")
            && !m3_syms.contains("EDENUSDT")
            && m5_syms.contains("SOLUSDT")
            && m5_syms.contains("LTCUSDT")
            && !m5_syms.contains("EDENUSDT")
            && m4_syms.contains("SOLUSDT")
            && !m4_syms.contains("LTCUSDT")
            && m4_syms.contains("EDENUSDT"),
        &format!("manual universe isolation failed: m3={m3_syms:?} m5={m5_syms:?} m4={m4_syms:?}"),
    )?;

    // All 29 causal differentials (116 tuples) reconciled to exact i128 E8 arithmetic
    let diffs = [
        (
            "m3_v2_minus_m3_ref",
            ArmId::M3CycleV2,
            ArmId::M3Ref,
            &summary.m3_v2_minus_m3_ref,
        ),
        (
            "m3_v3_minus_m3_ref",
            ArmId::M3TargetV3,
            ArmId::M3Ref,
            &summary.m3_v3_minus_m3_ref,
        ),
        (
            "m3_v3_minus_m3_v2",
            ArmId::M3TargetV3,
            ArmId::M3CycleV2,
            &summary.m3_v3_minus_m3_v2,
        ),
        (
            "m3_t01_minus_m3_ref",
            ArmId::M3Target01,
            ArmId::M3Ref,
            &summary.m3_t01_minus_m3_ref,
        ),
        (
            "m3_t01_minus_m3_v3",
            ArmId::M3Target01,
            ArmId::M3TargetV3,
            &summary.m3_t01_minus_m3_v3,
        ),
        (
            "m3_manual_minus_m3_ref",
            ArmId::M3Manual,
            ArmId::M3Ref,
            &summary.m3_manual_minus_m3_ref,
        ),
        (
            "m3_manual_minus_m3_v2",
            ArmId::M3Manual,
            ArmId::M3CycleV2,
            &summary.m3_manual_minus_m3_v2,
        ),
        (
            "m5_heavy_v2_minus_m5_heavy_ref",
            ArmId::M5HeavyCycleV2,
            ArmId::M5HeavyRef,
            &summary.m5_heavy_v2_minus_m5_heavy_ref,
        ),
        (
            "m5_heavy_v3_minus_m5_heavy_ref",
            ArmId::M5HeavyTargetV3,
            ArmId::M5HeavyRef,
            &summary.m5_heavy_v3_minus_m5_heavy_ref,
        ),
        (
            "m5_heavy_v3_minus_m5_heavy_v2",
            ArmId::M5HeavyTargetV3,
            ArmId::M5HeavyCycleV2,
            &summary.m5_heavy_v3_minus_m5_heavy_v2,
        ),
        (
            "m5_heavy_t01_minus_m5_heavy_ref",
            ArmId::M5HeavyTarget01,
            ArmId::M5HeavyRef,
            &summary.m5_heavy_t01_minus_m5_heavy_ref,
        ),
        (
            "m5_heavy_t01_minus_m5_heavy_v3",
            ArmId::M5HeavyTarget01,
            ArmId::M5HeavyTargetV3,
            &summary.m5_heavy_t01_minus_m5_heavy_v3,
        ),
        (
            "m5_manual_minus_m5_heavy_ref",
            ArmId::M5Manual,
            ArmId::M5HeavyRef,
            &summary.m5_manual_minus_m5_heavy_ref,
        ),
        (
            "m5_manual_minus_m5_heavy_v2",
            ArmId::M5Manual,
            ArmId::M5HeavyCycleV2,
            &summary.m5_manual_minus_m5_heavy_v2,
        ),
        (
            "m5_heavy_v2_minus_m3_v2",
            ArmId::M5HeavyCycleV2,
            ArmId::M3CycleV2,
            &summary.m5_heavy_v2_minus_m3_v2,
        ),
        (
            "m5_heavy_v3_minus_m3_v3",
            ArmId::M5HeavyTargetV3,
            ArmId::M3TargetV3,
            &summary.m5_heavy_v3_minus_m3_v3,
        ),
        (
            "m5_heavy_ref_minus_m3_ref",
            ArmId::M5HeavyRef,
            ArmId::M3Ref,
            &summary.m5_heavy_ref_minus_m3_ref,
        ),
        (
            "m4_fortress_v3_minus_m4_ref",
            ArmId::M4FortressV3,
            ArmId::M4Ref,
            &summary.m4_fortress_v3_minus_m4_ref,
        ),
        (
            "m4_v3_minus_m4_ref",
            ArmId::M4TargetV3,
            ArmId::M4Ref,
            &summary.m4_v3_minus_m4_ref,
        ),
        (
            "m4_v4_minus_m4_ref",
            ArmId::M4TargetV4,
            ArmId::M4Ref,
            &summary.m4_v4_minus_m4_ref,
        ),
        (
            "m4_t01_minus_m4_ref",
            ArmId::M4Target01,
            ArmId::M4Ref,
            &summary.m4_t01_minus_m4_ref,
        ),
        (
            "m4_t01_minus_m4_v3",
            ArmId::M4Target01,
            ArmId::M4TargetV3,
            &summary.m4_t01_minus_m4_v3,
        ),
        (
            "m4_v3_minus_m4_fortress_v3",
            ArmId::M4TargetV3,
            ArmId::M4FortressV3,
            &summary.m4_v3_minus_m4_fortress_v3,
        ),
        (
            "m4_v4_minus_m4_fortress_v3",
            ArmId::M4TargetV4,
            ArmId::M4FortressV3,
            &summary.m4_v4_minus_m4_fortress_v3,
        ),
        (
            "m4_v4_minus_m4_v3",
            ArmId::M4TargetV4,
            ArmId::M4TargetV3,
            &summary.m4_v4_minus_m4_v3,
        ),
        (
            "m4_manual_minus_m4_ref",
            ArmId::M4Manual,
            ArmId::M4Ref,
            &summary.m4_manual_minus_m4_ref,
        ),
        (
            "m4_manual_minus_m4_fortress_v3",
            ArmId::M4Manual,
            ArmId::M4FortressV3,
            &summary.m4_manual_minus_m4_fortress_v3,
        ),
        (
            "m4_ref_minus_m3_ref",
            ArmId::M4Ref,
            ArmId::M3Ref,
            &summary.m4_ref_minus_m3_ref,
        ),
        (
            "m4_fortress_v3_minus_m3_v2",
            ArmId::M4FortressV3,
            ArmId::M3CycleV2,
            &summary.m4_fortress_v3_minus_m3_v2,
        ),
    ];
    let total_tuples: usize = diffs.iter().map(|(_, _, _, v)| v.len()).sum();
    check(
        diffs.len() == 29 && total_tuples == 116,
        &format!(
            "expected 29 causal diffs (116 tuples), got {} ({total_tuples})",
            diffs.len()
        ),
    )?;
    for (lbl, arm_a, arm_b, dvec) in diffs {
        check(
            dvec.len() == 4,
            &format!("{lbl}: expected 4 tier tuples, got {}", dvec.len()),
        )?;
        for (tier, dm) in dvec {
            let pa = summary
                .portfolios
                .iter()
                .find(|p| p.arm == arm_a && p.tier == *tier)
                .ok_or("missing arm_a")?;
            let pb = summary
                .portfolios
                .iter()
                .find(|p| p.arm == arm_b && p.tier == *tier)
                .ok_or("missing arm_b")?;
            let exp_net = ((pa.realized_net_e8 - pb.realized_net_e8) as f64) / (E8_128 as f64);
            let exp_eq = ((pa.equity_mtm_e8 - pb.equity_mtm_e8) as f64) / (E8_128 as f64);
            check(
                (dm.net_usd_diff - exp_net).abs() < 1e-9
                    && (dm.equity_mtm_usd_diff - exp_eq).abs() < 1e-9,
                &format!("{lbl}@{tier}: differential mismatch"),
            )?;
        }
    }
    Ok(())
}

#[test]
fn test_2_fondo_1_5_and_hard_lock_1to1_isolation_across_m3_m5_m4_manual() -> TestResult {
    // Part A: M3Manual Tier200 isolated Fondo 1/5 + hard-lock reject/reimburse/30m cooldown
    {
        let dir = TempDirGuard::new("f15_m3_iso")?;
        let cmd_dir = dir.0.join("cmds");
        let live_path = dir.0.join("live_matrix.json");
        let mut run =
            AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier100(), CapitalTier::tier200()]);
        run.enable_vaults(&dir.0)?;
        run.enable_manual_cmd_dir(&cmd_dir)?;
        run.enable_live_matrix(&live_path, 1)?;
        seed_24_specs_and_books(&mut run, 100)?;

        // Trade 1: open SOLUSDT Long across all arms/tiers, lift bid to $101,
        // manually close (M3Manual, Tier100), (M5Manual, Tier200), (M4Manual, Tier200) -> puts ONLY them on 30m cooldown!
        let mut t = open_pos_causal(
            &mut run,
            10 * SEC,
            "SOLUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        run.process_event(&ev_book(
            t,
            "SOLUSDT",
            101 * E8,
            101 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        for (i, (arm_s, tier_s)) in [
            ("M3Manual", "Tier100"),
            ("M5Manual", "Tier200"),
            ("M4Manual", "Tier200"),
        ]
        .into_iter()
        .enumerate()
        {
            write_cmd_atomic(
                &cmd_dir,
                &format!("cd_{i}"),
                &json!({
                    "cmd_id": format!("cd-{i}"),
                    "arm": arm_s,
                    "tier": tier_s,
                    "action": "ManualPositionClose",
                    "symbol": "SOLUSDT",
                    "side": "Long"
                })
                .to_string(),
            )?;
        }
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        // Close remaining open SOLUSDT Long (including M3Manual Tier200) via natural TP win #1 (no cooldown!)
        t += 2 * SEC;
        let tp_px = 100 * E8 + (100 * E8 * 17) / 10_000;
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
            10_000 * E8,
        ))?;
        t += 20 * MS;
        run.process_event(&ev_obbo(t, "SOLUSDT", 100 * E8, 100 * E8 + 100_000))?;
        run.process_event(&ev_book(
            t,
            "SOLUSDT",
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;

        // Wins 2..=5 inside the 30m cooldown window -> ONLY M3Manual Tier200 (and M5/M4 Tier100) takes them;
        // M3Manual Tier100, M5Manual Tier200, M4Manual Tier200 remain blocked by cooldown at win_mod5 == 1, reserve == 0!
        for _w in 2..=5 {
            t = ((t / MIN) + 2) * MIN;
            t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        }
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let lm5 = read_json_value(&live_path)?;
        let m3_200 = find_lm_port(&lm5, "M3Manual", "Tier200")?;
        let m3_100 = find_lm_port(&lm5, "M3Manual", "Tier100")?;
        let m5_200 = find_lm_port(&lm5, "M5Manual", "Tier200")?;
        let m4_200 = find_lm_port(&lm5, "M4Manual", "Tier200")?;
        let res_m3 = m3_200["manual_reserve_e8"]
            .as_i64()
            .map(i128::from)
            .unwrap_or(0);
        let op_m3_pre = m3_200["op_wallet_e8"].as_i64().map(i128::from).unwrap_or(0);
        check(
            res_m3 > 0
                && m3_200["manual_win_mod5"] == 0
                && m3_100["manual_reserve_e8"] == 0
                && m3_100["manual_win_mod5"] == 1
                && m5_200["manual_reserve_e8"] == 0
                && m5_200["manual_win_mod5"] == 1
                && m4_200["manual_reserve_e8"] == 0
                && m4_200["manual_win_mod5"] == 1,
            &format!(
                "M3Manual Tier200 F1/5 isolation failed: m3_200={m3_200} m3_100={m3_100} m5_200={m5_200} m4_200={m4_200}"
            ),
        )?;

        // Open covered red AVAXUSDT (+2 bps bid => -3.5 bps net taker < res_m3)
        // and uncovered red DOTUSDT (-400 bps => loss >> res_m3)
        t += 5 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "AVAXUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 5 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "DOTUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        run.process_event(&ev_book(
            t,
            "AVAXUSDT",
            100 * E8 + 200_000,
            100 * E8 + 300_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_book(
            t,
            "DOTUSDT",
            96 * E8,
            96 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        // Reject uncovered DOTUSDT on M3Manual Tier200 -> logged to M3_Manual/events.jsonl ONLY
        write_cmd_atomic(
            &cmd_dir,
            "rej_dot_m3",
            &json!({
                "cmd_id": "m3-rej-dot",
                "arm": "M3Manual",
                "tier": "Tier200",
                "action": "ManualPositionClose",
                "symbol": "DOTUSDT",
                "side": "Long"
            })
            .to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let m3_evs_rej = read_jsonl_values(&dir.0.join("M3_Manual").join("events.jsonl"))?;
        let m5_evs_rej = read_jsonl_values(&dir.0.join("M5_Manual").join("events.jsonl"))?;
        let m4_evs_rej = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
        check(
            m3_evs_rej.iter().any(|e| {
                e["event_type"] == "manual_command_rejected"
                    && e["cmd_id"] == "m3-rej-dot"
                    && e["reason"] == "insufficient_manual_reserve"
                    && e["available_reserve_e8"].as_i64().map(i128::from) == Some(res_m3)
                    && e["required_reserve_e8"].as_i64().map(i128::from).unwrap_or(0) > res_m3
            }) && !m5_evs_rej.iter().any(|e| e["cmd_id"] == "m3-rej-dot")
                && !m4_evs_rej.iter().any(|e| e["cmd_id"] == "m3-rej-dot"),
            "M3Manual insufficient_manual_reserve reject must log exclusively to M3_Manual/events.jsonl",
        )?;

        // Close covered AVAXUSDT on M3Manual Tier200 -> 1:1 reimbursement + 30m cooldown isolated to (M3Manual, Tier200, AVAXUSDT, Long)
        let lm_pre_cov = read_json_value(&live_path)?;
        let m3_pre_cov = find_lm_port(&lm_pre_cov, "M3Manual", "Tier200")?;
        let avax_loss = m3_pre_cov["open_positions"]
            .as_array()
            .ok_or("m3 open_positions")?
            .iter()
            .find(|p| p["symbol"] == "AVAXUSDT")
            .and_then(|p| p["close_cost_taker_e8"].as_i64())
            .map(i128::from)
            .ok_or("missing AVAXUSDT close_cost_taker_e8")?;
        check(
            avax_loss > 0 && avax_loss <= res_m3,
            &format!("expected 0 < avax_loss({avax_loss}) <= res_m3({res_m3})"),
        )?;

        write_cmd_atomic(
            &cmd_dir,
            "ok_avax_m3",
            &json!({
                "cmd_id": "m3-ok-avax",
                "arm": "M3Manual",
                "tier": "Tier200",
                "action": "ManualPositionClose",
                "symbol": "AVAXUSDT",
                "side": "Long"
            })
            .to_string(),
        )?;
        t += 2 * SEC;
        let t_close_m3 = t;
        tick_oracle(&mut run, t)?;

        let lm_post_cov = read_json_value(&live_path)?;
        let m3_post = find_lm_port(&lm_post_cov, "M3Manual", "Tier200")?;
        let m3_100_post = find_lm_port(&lm_post_cov, "M3Manual", "Tier100")?;
        let m5_200_post = find_lm_port(&lm_post_cov, "M5Manual", "Tier200")?;
        let m4_200_post = find_lm_port(&lm_post_cov, "M4Manual", "Tier200")?;
        check(
            m3_post["active_slots"] == 1
                && m3_post["manual_reserve_e8"].as_i64().map(i128::from) == Some(res_m3 - avax_loss)
                && m3_post["max_abs_drift_e8"] == 0
                && m3_100_post["active_slots"] == 2
                && m5_200_post["active_slots"] == 2
                && m4_200_post["active_slots"] == 2,
            "covered close on M3Manual Tier200 must reimburse 1:1 without touching other manual tiers/arms",
        )?;
        // Verify exact 1:1 OpWallet reimbursement: closing AVAXUSDT restored op_wallet back to op_pre_cov (entry fees already paid on open)
        let op_pre_cov = m3_pre_cov["op_wallet_e8"]
            .as_i64()
            .map(i128::from)
            .unwrap_or(0);
        let op_post_cov = m3_post["op_wallet_e8"]
            .as_i64()
            .map(i128::from)
            .unwrap_or(0);
        check(
            op_post_cov == op_pre_cov && op_pre_cov < op_m3_pre,
            &format!("1:1 reimbursement OpWallet mismatch: pre={op_pre_cov} post={op_post_cov}"),
        )?;

        let m3_evs_ack = read_jsonl_values(&dir.0.join("M3_Manual").join("events.jsonl"))?;
        check(
            m3_evs_ack.iter().any(|e| {
                e["event_type"] == "manual_command_ack"
                    && e["cmd_id"] == "m3-ok-avax"
                    && e["reserve_reimbursed_e8"].as_i64().map(i128::from) == Some(avax_loss)
                    && e["manual_reserve_after_e8"].as_i64().map(i128::from)
                        == Some(res_m3 - avax_loss)
                    && e["cooldown_until_ns"] == t_close_m3 + MANUAL_COOLDOWN_NS
            }),
            "M3_Manual/events.jsonl missing 1:1 ack with exact cooldown",
        )?;

        // Cooldown isolation check: at +60s, (AVAXUSDT, Long) blocked on M3Manual Tier200,
        // while (AVAXUSDT, Short) SUCCEEDS on M3Manual Tier200!
        t = t_close_m3 + 60 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "AVAXUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;
        let lm_cd_l = read_json_value(&live_path)?;
        let m3_cd_l = find_lm_port(&lm_cd_l, "M3Manual", "Tier200")?;
        check(
            m3_cd_l["active_slots"] == 1
                && !m3_cd_l["open_positions"]
                    .as_array()
                    .ok_or("pos")?
                    .iter()
                    .any(|p| p["symbol"] == "AVAXUSDT"),
            "AVAXUSDT Long must stay blocked on M3Manual Tier200 during 30m cooldown",
        )?;

        t += 10 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "AVAXUSDT",
            Side::Short,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;
        let lm_cd_s = read_json_value(&live_path)?;
        let m3_cd_s = find_lm_port(&lm_cd_s, "M3Manual", "Tier200")?;
        check(
            m3_cd_s["active_slots"] == 2
                && m3_cd_s["open_positions"]
                    .as_array()
                    .ok_or("pos")?
                    .iter()
                    .any(|p| p["symbol"] == "AVAXUSDT" && p["side"] == "Short"),
            "opposite side (AVAXUSDT, Short) must NOT be blocked by Long cooldown on M3Manual Tier200",
        )?;
        check(
            run.finish(0)?.global_max_abs_drift_e8 == 0,
            "Part A drift != 0",
        )?;
    }

    // Part B: M5Manual Tier200 isolated Fondo 1/5 + hard-lock on exclusive M5_HEAVY_EXTRA_6 symbols
    {
        let dir = TempDirGuard::new("f15_m5_iso")?;
        let cmd_dir = dir.0.join("cmds");
        let live_path = dir.0.join("live_matrix.json");
        let mut run =
            AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier100(), CapitalTier::tier200()]);
        run.enable_vaults(&dir.0)?;
        run.enable_manual_cmd_dir(&cmd_dir)?;
        run.enable_live_matrix(&live_path, 1)?;
        seed_24_specs_and_books(&mut run, 100)?;

        // LTCUSDT belongs ONLY to M5_HEAVY_17 (excluded from M3_11 and UNIVERSE_18)!
        // Put M5Manual Tier100 on 30m cooldown via ManualPositionClose on win #1 while M5Manual Tier200 takes wins 1..=5.
        let mut t = open_pos_causal(
            &mut run,
            10 * SEC,
            "LTCUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        run.process_event(&ev_book(
            t,
            "LTCUSDT",
            101 * E8,
            101 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        write_cmd_atomic(
            &cmd_dir,
            "m5_t100_cd",
            &json!({
                "cmd_id": "m5-t100-cd",
                "arm": "M5Manual",
                "tier": "Tier100",
                "action": "ManualPositionClose",
                "symbol": "LTCUSDT",
                "side": "Long"
            })
            .to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        t += 2 * SEC;
        let tp_px = 100 * E8 + (100 * E8 * 17) / 10_000;
        run.process_event(&ev_book(
            t,
            "LTCUSDT",
            tp_px - 100_000,
            tp_px + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_obbo(t, "LTCUSDT", tp_px, tp_px + 100_000))?;
        run.process_event(&ev_trade(
            t + 10 * MS,
            "LTCUSDT",
            Side::Long,
            tp_px + 100_000,
            10_000 * E8,
        ))?;
        t += 20 * MS;
        run.process_event(&ev_obbo(t, "LTCUSDT", 100 * E8, 100 * E8 + 100_000))?;
        run.process_event(&ev_book(
            t,
            "LTCUSDT",
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        for _w in 2..=5 {
            t = ((t / MIN) + 2) * MIN;
            t = push_long_tp_win(&mut run, t, "LTCUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        }
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let lm5 = read_json_value(&live_path)?;
        let m5_200 = find_lm_port(&lm5, "M5Manual", "Tier200")?;
        let m5_100 = find_lm_port(&lm5, "M5Manual", "Tier100")?;
        let m3_200 = find_lm_port(&lm5, "M3Manual", "Tier200")?;
        let m4_200 = find_lm_port(&lm5, "M4Manual", "Tier200")?;
        let res_m5 = m5_200["manual_reserve_e8"]
            .as_i64()
            .map(i128::from)
            .unwrap_or(0);
        check(
            res_m5 > 0
                && m5_200["manual_win_mod5"] == 0
                && m5_100["manual_reserve_e8"] == 0
                && m5_100["manual_win_mod5"] == 1
                && m3_200["manual_reserve_e8"] == 0
                && m3_200["trades_closed"] == 0
                && m4_200["manual_reserve_e8"] == 0
                && m4_200["trades_closed"] == 0,
            "M5Manual Tier200 F1/5 isolation failed",
        )?;

        // Open covered red INJUSDT and uncovered red OPUSDT (both M5_HEAVY_EXTRA_6)
        t += 5 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "INJUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 5 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "OPUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        run.process_event(&ev_book(
            t,
            "INJUSDT",
            100 * E8 + 200_000,
            100 * E8 + 300_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_book(
            t,
            "OPUSDT",
            96 * E8,
            96 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        // Uncovered OPUSDT rejected in M5_Manual/events.jsonl ONLY
        write_cmd_atomic(
            &cmd_dir,
            "rej_op_m5",
            &json!({
                "cmd_id": "m5-rej-op",
                "arm": "M5Manual",
                "tier": "Tier200",
                "action": "ManualPositionClose",
                "symbol": "OPUSDT",
                "side": "Long"
            })
            .to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let m5_evs_rej = read_jsonl_values(&dir.0.join("M5_Manual").join("events.jsonl"))?;
        let m3_evs_rej = read_jsonl_values(&dir.0.join("M3_Manual").join("events.jsonl"))?;
        let m4_evs_rej = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
        check(
            m5_evs_rej.iter().any(|e| {
                e["event_type"] == "manual_command_rejected"
                    && e["cmd_id"] == "m5-rej-op"
                    && e["reason"] == "insufficient_manual_reserve"
                    && e["available_reserve_e8"].as_i64().map(i128::from) == Some(res_m5)
            }) && m3_evs_rej.is_empty()
                && m4_evs_rej.is_empty(),
            "M5Manual insufficient_manual_reserve reject must log exclusively to M5_Manual/events.jsonl",
        )?;

        // Covered INJUSDT closes 1-to-1 with 1:1 reimbursement + 30m cooldown on (M5Manual, Tier200, INJUSDT, Long)
        let lm_pre = read_json_value(&live_path)?;
        let m5_pre = find_lm_port(&lm_pre, "M5Manual", "Tier200")?;
        let inj_loss = m5_pre["open_positions"]
            .as_array()
            .ok_or("m5 open_positions")?
            .iter()
            .find(|p| p["symbol"] == "INJUSDT")
            .and_then(|p| p["close_cost_taker_e8"].as_i64())
            .map(i128::from)
            .ok_or("missing INJUSDT close_cost_taker_e8")?;
        let op_pre = m5_pre["op_wallet_e8"].as_i64().map(i128::from).unwrap_or(0);
        write_cmd_atomic(
            &cmd_dir,
            "ok_inj_m5",
            &json!({
                "cmd_id": "m5-ok-inj",
                "arm": "M5Manual",
                "tier": "Tier200",
                "action": "ManualPositionClose",
                "symbol": "INJUSDT",
                "side": "Long"
            })
            .to_string(),
        )?;
        t += 2 * SEC;
        let t_close_m5 = t;
        tick_oracle(&mut run, t)?;

        let lm_post = read_json_value(&live_path)?;
        let m5_post = find_lm_port(&lm_post, "M5Manual", "Tier200")?;
        let m5_100_post = find_lm_port(&lm_post, "M5Manual", "Tier100")?;
        check(
            m5_post["active_slots"] == 1
                && m5_post["op_wallet_e8"].as_i64().map(i128::from) == Some(op_pre)
                && m5_post["manual_reserve_e8"].as_i64().map(i128::from) == Some(res_m5 - inj_loss)
                && m5_post["max_abs_drift_e8"] == 0
                && m5_100_post["active_slots"] == 2,
            "M5Manual Tier200 covered close reimbursement or tier isolation failed",
        )?;

        // Verify 30m cooldown blocks INJUSDT Long on M5Manual Tier200 while HBARUSDT Long opens cleanly
        t = t_close_m5 + 60 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "INJUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 10 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "HBARUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;
        let lm_cd = read_json_value(&live_path)?;
        let m5_cd = find_lm_port(&lm_cd, "M5Manual", "Tier200")?;
        let pos_syms: BTreeSet<String> = m5_cd["open_positions"]
            .as_array()
            .ok_or("m5 pos")?
            .iter()
            .filter_map(|p| p["symbol"].as_str().map(str::to_owned))
            .collect();
        check(
            !pos_syms.contains("INJUSDT")
                && pos_syms.contains("HBARUSDT")
                && pos_syms.contains("OPUSDT"),
            &format!("M5Manual Tier200 cooldown isolation mismatch: {pos_syms:?}"),
        )?;

        // Verify typed deserialization of all M5_Manual events
        for line in fs::read_to_string(dir.0.join("M5_Manual").join("events.jsonl"))?
            .lines()
            .filter(|l| !l.trim().is_empty())
        {
            let _: VaultEventRecord = serde_json::from_str(line)?;
        }
        check(
            run.finish(0)?.global_max_abs_drift_e8 == 0,
            "Part B drift != 0",
        )?;
    }
    Ok(())
}

#[test]
fn test_3_stepper_set_manual_target_and_manual_cycle_flush_isolation() -> TestResult {
    // Part A: Stepper SetManualTarget (0..=590 bps) on M3Manual Tier200 ONLY
    {
        let dir = TempDirGuard::new("stepper_m3_iso")?;
        let cmd_dir = dir.0.join("cmds");
        let live_path = dir.0.join("live_matrix.json");
        let mut run =
            AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier100(), CapitalTier::tier200()]);
        run.enable_vaults(&dir.0)?;
        run.enable_manual_cmd_dir(&cmd_dir)?;
        run.enable_live_matrix(&live_path, 1)?;
        seed_24_specs_and_books(&mut run, 100)?;

        // Accumulate 5 wins on SOLUSDT so all 3 manual arms accumulate F1/5 > 0
        let mut t = 10 * SEC;
        for _ in 1..=5 {
            t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
            t = ((t / MIN) + 2) * MIN;
        }
        tick_oracle(&mut run, t)?;
        let lm_pre = read_json_value(&live_path)?;
        let mr_m3 = find_lm_port(&lm_pre, "M3Manual", "Tier200")?["manual_reserve_e8"]
            .as_i64()
            .unwrap_or(0);
        check(
            mr_m3 > 0,
            "expected M3Manual Tier200 F1/5 > 0 before stepper",
        )?;

        // Test out-of-range 591 rejection & boundary 590 acceptance & operational 150 bps arming on M3Manual Tier200
        write_cmd_atomic(
            &cmd_dir,
            "01_bad_591",
            &json!({"cmd_id":"st-591","op":"set_target","arm":"M3Manual","tier":"Tier200","target_bps":591}).to_string(),
        )?;
        write_cmd_atomic(
            &cmd_dir,
            "02_ok_590",
            &json!({"cmd_id":"st-590","op":"set_target","arm":"M3Manual","tier":"Tier200","target_bps":590}).to_string(),
        )?;
        write_cmd_atomic(
            &cmd_dir,
            "03_ok_150",
            &json!({"cmd_id":"st-150","op":"set_target","arm":"M3Manual","tier":"Tier200","target_bps":150}).to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let lm_armed = read_json_value(&live_path)?;
        check(
            find_lm_port(&lm_armed, "M3Manual", "Tier200")?["target_bps"] == 150
                && find_lm_port(&lm_armed, "M3Manual", "Tier100")?["target_bps"] == 0
                && find_lm_port(&lm_armed, "M5Manual", "Tier200")?["target_bps"] == 0
                && find_lm_port(&lm_armed, "M4Manual", "Tier200")?["target_bps"] == 0,
            "SetManualTarget must arm ONLY M3Manual Tier200 without affecting other tiers/manual arms",
        )?;

        // Open SOLUSDT Long and cross +150 bps post-taker -> fires CycleTargetFlush ONLY on M3Manual Tier200!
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
        tick_oracle(&mut run, t)?;

        let lm_post = read_json_value(&live_path)?;
        let m3_200 = find_lm_port(&lm_post, "M3Manual", "Tier200")?;
        let m3_100 = find_lm_port(&lm_post, "M3Manual", "Tier100")?;
        let m5_200 = find_lm_port(&lm_post, "M5Manual", "Tier200")?;
        let m4_200 = find_lm_port(&lm_post, "M4Manual", "Tier200")?;
        check(
            m3_200["cycles_completed"] == 1
                && m3_200["active_slots"] == 0
                && m3_200["vault_locked_e8"].as_i64().unwrap_or(0) > 0
                && m3_200["manual_reserve_e8"].as_i64() == Some(mr_m3)
                && m3_200["max_abs_drift_e8"] == 0
                && m3_100["cycles_completed"] == 0
                && m3_100["active_slots"] == 1
                && m3_100["vault_locked_e8"] == 0
                && m5_200["cycles_completed"] == 0
                && m5_200["active_slots"] == 1
                && m5_200["vault_locked_e8"] == 0
                && m4_200["cycles_completed"] == 0
                && m4_200["active_slots"] == 1
                && m4_200["vault_locked_e8"] == 0,
            "M3Manual Tier200 stepper CycleTargetFlush isolation or NET_50_50/F1/5 preservation failed",
        )?;

        // Reset back to 0 (OFF) -> restores MANUAL keeping cycles_completed == 1
        write_cmd_atomic(
            &cmd_dir,
            "04_off_0",
            &json!({"cmd_id":"st-0","op":"set_target","arm":"M3Manual","tier":"Tier200","target_bps":0}).to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;
        let lm_off = read_json_value(&live_path)?;
        let m3_off = find_lm_port(&lm_off, "M3Manual", "Tier200")?;
        check(
            m3_off["target_bps"] == 0
                && m3_off["cycles_completed"] == 1
                && m3_off["cycle_flush"]["cycle_state"] == "MANUAL",
            "SetManualTarget=0 must restore MANUAL state",
        )?;

        let sum = run.finish(0)?;
        check(
            sum.global_max_abs_drift_e8 == 0,
            "Part A stepper drift != 0",
        )?;
        let m3_trs = read_vault_trades(&dir.0, "M3_Manual")?;
        check(
            m3_trs.iter().any(|tr| {
                tr.tier == CapitalTier::tier200() && tr.exit_reason == ExitReason::CycleTargetFlush
            }),
            "M3_Manual/trades.jsonl missing CycleTargetFlush exit",
        )?;
        let m3_evs = read_jsonl_values(&dir.0.join("M3_Manual").join("events.jsonl"))?;
        check(
            m3_evs.iter().any(|e| {
                e["event_type"] == "manual_command_rejected"
                    && e["cmd_id"] == "st-591"
                    && e["reason"] == "target_bps_out_of_range"
            }) && m3_evs.iter().any(|e| {
                e["event_type"] == "manual_command_ack"
                    && e["cmd_id"] == "st-590"
                    && e["target_bps_after"] == 590
            }),
            "M3_Manual/events.jsonl missing 591 reject or 590 boundary ack",
        )?;
    }

    // Part B: ManualCycleFlush on M3Manual & M5Manual (unit Carve-Out + NET_50_50 + E2E isolation)
    {
        let tier = CapitalTier::tier200();
        let w0 = tier.initial_wallet_e8();
        let sig_eng = SignalEngine::default();
        let mut books = BTreeMap::new();
        books.insert("SOLUSDT".into(), (100 * E8, 100 * E8 + 100_000));
        for arm in [ArmId::M3Manual, ArmId::M5Manual] {
            let mut ledger = PortfolioLedger::new(arm, tier);
            let mut ctrl = ManualCycleController::new(w0);
            ctrl.state.liq_debt_e8 = 4 * E8_128;
            ledger.wallet_e8 += 10 * E8_128;
            ledger.cumulative_gross_pnl_e8 += 10 * E8_128;
            // Gain=$10 - Debt=$4 = $6 -> 50% Vault ($3), 50% Retained ($3)
            let (ev, _) = ctrl.close_all_and_flush(
                (10 * SEC, 10 * SEC),
                &mut ledger,
                &books,
                &sig_eng,
                |_, _| Ok(()),
            )?;
            check(
                ev.variant == CycleFlushVariant::Manual
                    && ev.debt_paid_e8 == 4 * E8_128
                    && ev.vault_transfer_e8 == 3 * E8_128
                    && ev.op_wallet_after_e8 == w0 + 7 * E8_128
                    && ev.drift_e8 == 0,
                &format!("{arm:?}: Carve-Out + NET_50_50 math mismatch"),
            )?;
        }

        // E2E sequential ManualCycleFlush on M3Manual then M5Manual leaving remaining manual arms untouched
        let dir = TempDirGuard::new("mcf_m3_m5_iso")?;
        let cmd_dir = dir.0.join("cmds");
        let live_path = dir.0.join("live_matrix.json");
        let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
        run.enable_vaults(&dir.0)?;
        run.enable_manual_cmd_dir(&cmd_dir)?;
        run.enable_live_matrix(&live_path, 1)?;
        seed_24_specs_and_books(&mut run, 100)?;

        let mut t = 10 * SEC;
        for _ in 1..=5 {
            t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
            t = ((t / MIN) + 2) * MIN;
        }
        t = open_pos_causal(
            &mut run,
            t,
            "AVAXUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 5 * SEC;
        t = open_pos_causal(
            &mut run,
            t,
            "DOTUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        for sym in ["AVAXUSDT", "DOTUSDT"] {
            run.process_event(&ev_book(
                t,
                sym,
                104 * E8,
                104 * E8 + 100_000,
                1_000 * E8,
                1_000 * E8,
            ))?;
        }
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let lm0 = read_json_value(&live_path)?;
        let mr_m3 = find_lm_port(&lm0, "M3Manual", "Tier200")?["manual_reserve_e8"]
            .as_i64()
            .unwrap_or(0);
        let mr_m5 = find_lm_port(&lm0, "M5Manual", "Tier200")?["manual_reserve_e8"]
            .as_i64()
            .unwrap_or(0);
        let mr_m4 = find_lm_port(&lm0, "M4Manual", "Tier200")?["manual_reserve_e8"]
            .as_i64()
            .unwrap_or(0);
        check(
            mr_m3 > 0 && mr_m5 > 0 && mr_m4 > 0,
            "all 3 manual arms must hold F1/5 > 0 before flush",
        )?;

        // Flush M3Manual Tier200 ONLY
        write_cmd_atomic(
            &cmd_dir,
            "01_flush_m3",
            &json!({"cmd_id":"mcf-m3","arm":"M3Manual","tier":"Tier200","action":"ManualCycleFlush"}).to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let lm1 = read_json_value(&live_path)?;
        let m3_1 = find_lm_port(&lm1, "M3Manual", "Tier200")?;
        let m5_1 = find_lm_port(&lm1, "M5Manual", "Tier200")?;
        let m4_1 = find_lm_port(&lm1, "M4Manual", "Tier200")?;
        check(
            m3_1["active_slots"] == 0
                && m3_1["cycles_completed"] == 1
                && m3_1["vault_locked_e8"].as_i64().unwrap_or(0) > 0
                && m3_1["manual_reserve_e8"].as_i64() == Some(mr_m3)
                && m3_1["cycle_flush"]["cycle_state"] == CyclePhase::Manual.as_str()
                && m5_1["active_slots"] == 2
                && m5_1["cycles_completed"] == 0
                && m5_1["vault_locked_e8"] == 0
                && m5_1["manual_reserve_e8"].as_i64() == Some(mr_m5)
                && m4_1["active_slots"] == 2
                && m4_1["cycles_completed"] == 0
                && m4_1["vault_locked_e8"] == 0
                && m4_1["manual_reserve_e8"].as_i64() == Some(mr_m4),
            "ManualCycleFlush on M3Manual must flush M3Manual with NET_50_50 & F1/5 intact leaving M5Manual & M4Manual untouched",
        )?;

        // Now flush M5Manual Tier200 ONLY -> M4Manual still untouched!
        write_cmd_atomic(
            &cmd_dir,
            "02_flush_m5",
            &json!({"cmd_id":"mcf-m5","arm":"M5Manual","tier":"Tier200","action":"ManualCycleFlush"}).to_string(),
        )?;
        t += 2 * SEC;
        tick_oracle(&mut run, t)?;

        let lm2 = read_json_value(&live_path)?;
        let m5_2 = find_lm_port(&lm2, "M5Manual", "Tier200")?;
        let m4_2 = find_lm_port(&lm2, "M4Manual", "Tier200")?;
        check(
            m5_2["active_slots"] == 0
                && m5_2["cycles_completed"] == 1
                && m5_2["vault_locked_e8"].as_i64().unwrap_or(0) > 0
                && m5_2["manual_reserve_e8"].as_i64() == Some(mr_m5)
                && m4_2["active_slots"] == 2
                && m4_2["cycles_completed"] == 0
                && m4_2["vault_locked_e8"] == 0
                && m4_2["manual_reserve_e8"].as_i64() == Some(mr_m4),
            "ManualCycleFlush on M5Manual must flush M5Manual leaving M4Manual untouched",
        )?;

        check(
            run.finish(0)?.global_max_abs_drift_e8 == 0,
            "Part B flush drift != 0",
        )?;
        for (vdir, cid) in [("M3_Manual", "mcf-m3"), ("M5_Manual", "mcf-m5")] {
            let trs = read_vault_trades(&dir.0, vdir)?;
            let fl_syms: BTreeSet<String> = trs
                .iter()
                .filter(|tr| tr.exit_reason == ExitReason::ManualCycleFlush)
                .map(|tr| tr.symbol.clone())
                .collect();
            check(
                fl_syms.contains("AVAXUSDT") && fl_syms.contains("DOTUSDT"),
                &format!("{vdir}: missing ManualCycleFlush trades for AVAXUSDT & DOTUSDT"),
            )?;
            let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
            check(
                evs.iter().any(|e| {
                    e["event_type"] == "manual_command_ack"
                        && e["cmd_id"] == cid
                        && e["closed_count"] == 2
                        && e["cycles_completed"] == 1
                }),
                &format!("{vdir}: missing ManualCycleFlush ack {cid}"),
            )?;
        }
    }
    Ok(())
}

#[test]
fn test_4_strict_hard_lock_against_all_13_autonomous_arms() -> TestResult {
    let auto_arms: Vec<ArmId> = ArmId::ALL.into_iter().filter(|a| !a.is_manual()).collect();
    check(auto_arms.len() == 13, "expected exactly 13 autonomous arms")?;

    let dir = TempDirGuard::new("hard_lock_13_auto")?;
    let cmd_dir = dir.0.join("cmds");
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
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
    t += 2 * SEC;
    tick_oracle(&mut run, t)?;

    // Snapshot exact pre-command state of all 13 autonomous arms
    let lm_before = read_json_value(&live_path)?;
    let mut pre_state: BTreeMap<String, (i64, u64, u64, i64, u64, u64)> = BTreeMap::new();
    for arm in &auto_arms {
        let arm_s = format!("{arm:?}");
        let p = find_lm_port(&lm_before, &arm_s, "Tier200")?;
        check(
            p["active_slots"] == 1,
            &format!("{arm_s}: expected 1 open SOLUSDT slot before hostile commands"),
        )?;
        pre_state.insert(
            arm_s,
            (
                p["op_wallet_e8"].as_i64().ok_or("op")?,
                p["trades_closed"].as_u64().ok_or("tc")?,
                p["cycles_completed"].as_u64().ok_or("cc")?,
                p["vault_locked_e8"].as_i64().ok_or("vl")?,
                p["target_bps"].as_u64().ok_or("tb")?,
                p["active_slots"].as_u64().ok_or("as")?,
            ),
        );
    }

    // Send ALL 3 manual actions against EVERY SINGLE ONE of the 13 autonomous arms (39 hostile commands)
    for (cmd_idx, arm) in auto_arms.iter().enumerate() {
        let arm_s = format!("{arm:?}");
        let payloads = [
            json!({
                "cmd_id": format!("auto-pos-{cmd_idx}"),
                "arm": arm_s,
                "tier": "Tier200",
                "action": "ManualPositionClose",
                "symbol": "SOLUSDT",
                "side": "Long"
            }),
            json!({
                "cmd_id": format!("auto-cyc-{cmd_idx}"),
                "arm": arm_s,
                "tier": "Tier200",
                "action": "ManualCycleFlush"
            }),
            json!({
                "cmd_id": format!("auto-tgt-{cmd_idx}"),
                "arm": arm_s,
                "tier": "Tier200",
                "op": "set_target",
                "target_bps": 100
            }),
        ];
        for (j, body) in payloads.iter().enumerate() {
            write_cmd_atomic(&cmd_dir, &format!("h_{cmd_idx:02}_{j}"), &body.to_string())?;
        }
    }

    t += 2 * SEC;
    tick_oracle(&mut run, t)?;
    let rem_files = fs::read_dir(&cmd_dir)?.filter_map(Result::ok).count();
    check(rem_files == 0, "all 39 hostile cmd files must be consumed")?;

    // Verify ZERO state mutation on EVERY SINGLE ONE of the 13 autonomous arms
    let lm_after = read_json_value(&live_path)?;
    for arm in &auto_arms {
        let arm_s = format!("{arm:?}");
        let p = find_lm_port(&lm_after, &arm_s, "Tier200")?;
        let after = (
            p["op_wallet_e8"].as_i64().ok_or("op")?,
            p["trades_closed"].as_u64().ok_or("tc")?,
            p["cycles_completed"].as_u64().ok_or("cc")?,
            p["vault_locked_e8"].as_i64().ok_or("vl")?,
            p["target_bps"].as_u64().ok_or("tb")?,
            p["active_slots"].as_u64().ok_or("as")?,
        );
        check(
            pre_state.get(&arm_s) == Some(&after) && p["max_abs_drift_e8"] == 0,
            &format!("{arm_s}: autonomous state mutated after rejected manual commands!"),
        )?;
    }

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "hard-lock drift != 0")?;

    // Collect manual_command_rejected events across manual vaults (fallback logs to M4_Manual)
    let mut rej_by_arm: BTreeMap<String, usize> = BTreeMap::new();
    for vdir in ["M3_Manual", "M5_Manual", "M4_Manual"] {
        for ev in read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))? {
            if ev["event_type"] == "manual_command_rejected" && ev["reason"] == "arm_not_manual" {
                if let Some(ra) = ev["requested_arm"].as_str() {
                    *rej_by_arm.entry(ra.to_owned()).or_insert(0) += 1;
                }
            }
        }
    }
    check(
        rej_by_arm.len() == 13 && rej_by_arm.values().all(|&c| c == 3),
        &format!("expected exact 3 arm_not_manual rejects for each of 13 autonomous arms, got {rej_by_arm:?}"),
    )?;

    // Zero manual trades inside any autonomous vault
    for arm in &auto_arms {
        let vdir = policy_for(*arm).vault_dir_name();
        let trs = read_vault_trades(&dir.0, vdir)?;
        check(
            !trs.iter().any(|tr| {
                matches!(
                    tr.exit_reason,
                    ExitReason::ManualPositionClose | ExitReason::ManualCycleFlush
                )
            }),
            &format!("{vdir}: autonomous vault contains manual exit reason!"),
        )?;
    }
    Ok(())
}

#[test]
fn test_5_layout_invariants_and_bg01_tier100_across_all_16_vaults() -> TestResult {
    check(
        size_of::<Bg01ArmTray>() <= 20_480
            && size_of::<[Bg01ArmTray; 16]>() <= 327_680
            && size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680
            && size_of::<ManualReserveState>() == 64
            && size_of::<[[ManualReserveState; 4]; 3]>() == 768
            && size_of::<[[ManualReserveState; 4]; ArmId::MANUAL_COUNT]>() == 768,
        "layout size_of invariants failed",
    )?;

    let dir = TempDirGuard::new("bg01_all_16")?;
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
    let sum = run.finish(0)?;
    check(
        sum.m_cum_ref == 344 && sum.portfolios.len() == 64 && sum.global_max_abs_drift_e8 == 0,
        "BG-01 16-arm summary invariants failed",
    )?;

    for arm in ArmId::ALL {
        let vdir = policy_for(arm).vault_dir_name();
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let bg01: Vec<&Value> = evs
            .iter()
            .filter(|e| e["event_type"] == "post_tp_first_hit_60s")
            .collect();
        check(
            bg01.len() == 1 && bg01[0]["tier"] == "Tier100",
            &format!(
                "{vdir}: expected exact 1 Tier100 BG-01 [1T] event, got {}",
                bg01.len()
            ),
        )?;
    }
    Ok(())
}

#[test]
fn test_6_live_matrix_1hz_open_positions_contract_manual_vs_autonomous() -> TestResult {
    let dir = TempDirGuard::new("lm_open_pos_64")?;
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&dir.0, false)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Build F1/5 > 0 on all 3 manual arms across all 4 tiers via 5 TP wins on SOLUSDT
    let mut t = 10 * SEC;
    for _ in 1..=5 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        t = ((t / MIN) + 2) * MIN;
    }

    // Open positions across shared + family-specific universes:
    // - UNIUSDT (shared): green (+9 bps bid -> net +3.5 bps > 0, below Target01 threshold)
    // - AVAXUSDT (shared): covered red (+2 bps bid -> net -3.5 bps < F1/5)
    // - DOTUSDT (shared): uncovered red (-400 bps bid -> loss >> F1/5)
    // - LTCUSDT (M5-only): covered red (+2 bps bid)
    // - EDENUSDT (M4-only): covered red (+2 bps bid)
    for sym in ["UNIUSDT", "AVAXUSDT", "DOTUSDT", "LTCUSDT", "EDENUSDT"] {
        t = open_pos_causal(&mut run, t, sym, Side::Long, 100 * E8, 100_000, 1_000 * E8)?;
        t += 2 * SEC;
    }

    // Move BBOs and advance +12s so age_secs >= 12.0 on 1 Hz flush
    t += 12 * SEC;
    for (sym, bid) in [
        ("UNIUSDT", 100 * E8 + 9_000_000),
        ("AVAXUSDT", 100 * E8 + 2_000_000),
        ("DOTUSDT", 96 * E8),
        ("LTCUSDT", 100 * E8 + 2_000_000),
        ("EDENUSDT", 100 * E8 + 2_000_000),
    ] {
        run.process_event(&ev_book(t, sym, bid, bid + 100_000, 1_000 * E8, 1_000 * E8))?;
    }
    t += 2 * SEC;
    tick_oracle(&mut run, t)?;

    let lm = read_json_value(&live_path)?;
    check(
        lm["m_cum_ref"] == 344 && lm["global_max_abs_drift_e8"] == 0,
        "live_matrix header contract failed",
    )?;
    let ports = lm["portfolios"]
        .as_array()
        .ok_or("live_matrix portfolios array missing")?;
    check(ports.len() == 64, "expected 64 portfolios in live_matrix")?;

    let mut verified_manual_ports = 0usize;
    let mut verified_auto_ports = 0usize;
    for p in ports {
        let arm: ArmId = serde_json::from_value(p["arm"].clone())?;
        let is_man = arm.is_manual();
        let active_slots = p["active_slots"].as_u64().ok_or("active_slots")? as usize;
        let port_upnl_e8 = p["upnl_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("port upnl_e8")?;
        let w_op_e8 = p["w_op_e8"].as_i64().map(i128::from).ok_or("w_op_e8")?;
        let mr_e8 = p["manual_reserve_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("manual_reserve_e8")?;
        let ops = p["open_positions"]
            .as_array()
            .ok_or("portfolio missing open_positions array")?;
        check(
            ops.len() == active_slots && !ops.is_empty(),
            &format!(
                "{arm:?}: open_positions len {} != active_slots {active_slots}",
                ops.len()
            ),
        )?;

        let mut sum_upnl_e8 = 0_i128;
        let mut prev_sort_key: Option<(i128, String)> = None;
        for pos in ops {
            let obj = pos.as_object().ok_or("open_position must be object")?;
            let sym = obj
                .get("symbol")
                .and_then(Value::as_str)
                .ok_or("missing symbol")?;
            let side = obj
                .get("side")
                .and_then(Value::as_str)
                .ok_or("missing side")?;
            let upnl_e8 = obj
                .get("upnl_e8")
                .and_then(Value::as_i64)
                .map(i128::from)
                .ok_or("missing upnl_e8")?;
            let upnl_usd = obj
                .get("upnl_usd")
                .and_then(Value::as_f64)
                .ok_or("missing upnl_usd")?;
            let upnl_pct_cap = obj
                .get("upnl_pct_cap")
                .and_then(Value::as_f64)
                .ok_or("missing upnl_pct_cap")?;
            let age_secs = obj
                .get("age_secs")
                .and_then(Value::as_f64)
                .ok_or("missing age_secs")?;

            let exp_usd = (upnl_e8 as f64) / (E8_128 as f64);
            let exp_pct = ((upnl_e8 as f64) / (w_op_e8.max(1) as f64)) * 100.0;
            check(
                side == "Long"
                    && (upnl_usd - exp_usd).abs() < 1e-9
                    && (upnl_pct_cap - exp_pct).abs() < 1e-9
                    && age_secs >= 12.0,
                &format!("{arm:?}/{sym}: open_position field arithmetic/age mismatch"),
            )?;

            let key = (upnl_e8, sym.to_owned());
            if let Some(prev) = &prev_sort_key {
                check(
                    prev <= &key,
                    "open_positions must be sorted ascending by (upnl_e8, symbol)",
                )?;
            }
            prev_sort_key = Some(key);
            sum_upnl_e8 += upnl_e8;

            if is_man {
                let cc = obj
                    .get("close_cost_taker_e8")
                    .and_then(Value::as_i64)
                    .map(i128::from)
                    .ok_or("manual open_position missing close_cost_taker_e8")?;
                let cov = obj
                    .get("reserve_covered")
                    .and_then(Value::as_bool)
                    .ok_or("manual open_position missing reserve_covered")?;
                let sf = obj
                    .get("reserve_shortfall_e8")
                    .and_then(Value::as_i64)
                    .map(i128::from)
                    .ok_or("manual open_position missing reserve_shortfall_e8")?;
                let exp_loss = upnl_e8.saturating_neg().max(0);
                let exp_cov = exp_loss <= mr_e8.max(0);
                let exp_sf = exp_loss.saturating_sub(mr_e8.max(0)).max(0);
                check(
                    cc == exp_loss && cov == exp_cov && sf == exp_sf,
                    &format!("{arm:?}/{sym}: manual F1/5 coverage fields mismatch"),
                )?;
            } else {
                check(
                    !obj.contains_key("close_cost_taker_e8")
                        && !obj.contains_key("reserve_covered")
                        && !obj.contains_key("reserve_shortfall_e8"),
                    &format!("autonomous {arm:?}/{sym} MUST omit manual reserve fields"),
                )?;
            }
        }
        check(
            sum_upnl_e8 == port_upnl_e8,
            &format!("{arm:?}: sum(open_positions.upnl_e8) != portfolio.upnl_e8"),
        )?;

        if is_man {
            verified_manual_ports += 1;
            let by_sym: BTreeMap<&str, &Value> = ops
                .iter()
                .filter_map(|o| o["symbol"].as_str().map(|s| (s, o)))
                .collect();
            let uni = by_sym.get("UNIUSDT").ok_or("manual missing UNIUSDT")?;
            let avax = by_sym.get("AVAXUSDT").ok_or("manual missing AVAXUSDT")?;
            let dot = by_sym.get("DOTUSDT").ok_or("manual missing DOTUSDT")?;
            check(
                uni["upnl_e8"].as_i64().unwrap_or(0) > 0
                    && uni["close_cost_taker_e8"] == 0
                    && uni["reserve_covered"] == true
                    && uni["reserve_shortfall_e8"] == 0,
                &format!(
                    "{arm:?}: green UNIUSDT must have close_cost=0, covered=true, shortfall=0"
                ),
            )?;
            check(
                avax["upnl_e8"].as_i64().unwrap_or(0) < 0
                    && avax["close_cost_taker_e8"].as_i64().unwrap_or(0) > 0
                    && avax["reserve_covered"] == true
                    && avax["reserve_shortfall_e8"] == 0,
                &format!("{arm:?}: covered red AVAXUSDT mismatch"),
            )?;
            check(
                dot["upnl_e8"].as_i64().unwrap_or(0) < 0
                    && dot["close_cost_taker_e8"].as_i64().unwrap_or(0) > 0
                    && dot["reserve_covered"] == false
                    && dot["reserve_shortfall_e8"].as_i64().unwrap_or(0) > 0,
                &format!("{arm:?}: uncovered red DOTUSDT mismatch"),
            )?;
            match arm {
                ArmId::M3Manual => check(
                    !by_sym.contains_key("LTCUSDT") && !by_sym.contains_key("EDENUSDT"),
                    "M3Manual open_positions must exclude LTCUSDT & EDENUSDT",
                )?,
                ArmId::M5Manual => check(
                    by_sym.contains_key("LTCUSDT") && !by_sym.contains_key("EDENUSDT"),
                    "M5Manual open_positions must include LTCUSDT and exclude EDENUSDT",
                )?,
                ArmId::M4Manual => check(
                    !by_sym.contains_key("LTCUSDT") && by_sym.contains_key("EDENUSDT"),
                    "M4Manual open_positions must include EDENUSDT and exclude LTCUSDT",
                )?,
                _ => {}
            }
        } else {
            verified_auto_ports += 1;
        }
    }
    check(
        verified_manual_ports == 12 && verified_auto_ports == 52,
        &format!(
            "expected 12 manual + 52 autonomous portfolios, got {verified_manual_ports} + {verified_auto_ports}"
        ),
    )?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "final drift != 0")?;
    let lm_final = read_json_value(&live_path)?;
    check(
        lm_final["status"] == "FINAL_SUMMARY"
            && lm_final["total_open_positions"] == 0
            && lm_final["global_max_abs_drift_e8"] == 0
            && lm_final["portfolios"]
                .as_array()
                .ok_or("final ports")?
                .iter()
                .all(|p| p["open_positions"].as_array().is_some_and(Vec::is_empty)),
        "FINAL_SUMMARY must expose empty open_positions across all 64 portfolios with zero drift",
    )?;
    Ok(())
}
