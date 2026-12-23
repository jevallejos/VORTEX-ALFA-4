#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::Value;
use vortex_alfa::application::ablation_bg01_tracker::Bg01ArmTray;
use vortex_alfa::application::ablation_fifo::FifoDualClockEngine;
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_manual_reserve::{check_close_covered, ManualReserveState};
use vortex_alfa::application::ablation_runner::{AblationRunner, AblationSummary, M_CUM_REF};
use vortex_alfa::application::ablation_target_cycle::TargetCycleController;
use vortex_alfa::application::ablation_vault_events::VaultEventRecord;
use vortex_alfa::application::ablation_vault_types::{
    VaultLatestState, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::universes::{
    all_v43_tradeable_union, M3_11, M5_HEAVY_17, ORACLE_SYMBOL, UNIVERSE_18,
};
use vortex_alfa::domain::arms::{active_arm_registry, policy_for, ACTIVE_ARMS};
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

const _: () = assert!(size_of::<ManualReserveState>() == 64);
const _: () = assert!(size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43g_{tag}_{}_{seq}", std::process::id()));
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
    fs::read_to_string(vault_dir.join(vdir).join("trades.jsonl"))?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<VaultTradeRecord>(l).map_err(Into::into))
        .collect()
}

#[test]
fn test_1_matrix_16x4_mcum344_tcrit_29diffs_24syms_zero_drift() -> TestResult {
    let reg = active_arm_registry();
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
    let active_ids: Vec<ArmId> = ACTIVE_ARMS.iter().map(|p| p.spec().id).collect();
    check(
        ArmId::COUNT == 16
            && ArmId::ALL == expected_order
            && active_ids == expected_order
            && reg.len() == 16
            && ArmId::ALL[4] == ArmId::M3Manual
            && ArmId::ALL[9] == ArmId::M5Manual
            && ArmId::ALL[15] == ArmId::M4Manual,
        "16-arm canonical M3->M5->M4 order with M3Manual/M5Manual/M4Manual mismatch",
    )?;
    check(M_CUM_REF == 344, "M_CUM_REF must equal 344")?;
    let tc = t_crit_holm(M_CUM_REF)?;
    check(
        (tc - 4.1806).abs() < 0.0002,
        &format!("t_crit_holm(344) mismatch: {tc}"),
    )?;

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
    check(
        summary.m_cum_ref == 344
            && summary.specs_loaded == 24
            && summary.portfolios.len() == 64
            && sum_all.arm_vaults.len() == 16
            && latest.snapshots.len() == 64
            && summary.global_max_abs_drift_e8 == 0
            && sum_all.global_max_abs_drift_e8 == 0
            && latest.global_max_abs_drift_e8 == 0,
        "16x4=64 / M_CUM_REF=344 / 24 syms / 0 drift failed",
    )?;

    let diffs = [
        (ArmId::M3CycleV2, ArmId::M3Ref, &summary.m3_v2_minus_m3_ref),
        (ArmId::M3TargetV3, ArmId::M3Ref, &summary.m3_v3_minus_m3_ref),
        (
            ArmId::M3TargetV3,
            ArmId::M3CycleV2,
            &summary.m3_v3_minus_m3_v2,
        ),
        (
            ArmId::M3Target01,
            ArmId::M3Ref,
            &summary.m3_t01_minus_m3_ref,
        ),
        (
            ArmId::M3Target01,
            ArmId::M3TargetV3,
            &summary.m3_t01_minus_m3_v3,
        ),
        (
            ArmId::M3Manual,
            ArmId::M3Ref,
            &summary.m3_manual_minus_m3_ref,
        ),
        (
            ArmId::M3Manual,
            ArmId::M3CycleV2,
            &summary.m3_manual_minus_m3_v2,
        ),
        (
            ArmId::M5HeavyCycleV2,
            ArmId::M5HeavyRef,
            &summary.m5_heavy_v2_minus_m5_heavy_ref,
        ),
        (
            ArmId::M5HeavyTargetV3,
            ArmId::M5HeavyRef,
            &summary.m5_heavy_v3_minus_m5_heavy_ref,
        ),
        (
            ArmId::M5HeavyTargetV3,
            ArmId::M5HeavyCycleV2,
            &summary.m5_heavy_v3_minus_m5_heavy_v2,
        ),
        (
            ArmId::M5HeavyTarget01,
            ArmId::M5HeavyRef,
            &summary.m5_heavy_t01_minus_m5_heavy_ref,
        ),
        (
            ArmId::M5HeavyTarget01,
            ArmId::M5HeavyTargetV3,
            &summary.m5_heavy_t01_minus_m5_heavy_v3,
        ),
        (
            ArmId::M5Manual,
            ArmId::M5HeavyRef,
            &summary.m5_manual_minus_m5_heavy_ref,
        ),
        (
            ArmId::M5Manual,
            ArmId::M5HeavyCycleV2,
            &summary.m5_manual_minus_m5_heavy_v2,
        ),
        (
            ArmId::M5HeavyCycleV2,
            ArmId::M3CycleV2,
            &summary.m5_heavy_v2_minus_m3_v2,
        ),
        (
            ArmId::M5HeavyTargetV3,
            ArmId::M3TargetV3,
            &summary.m5_heavy_v3_minus_m3_v3,
        ),
        (
            ArmId::M5HeavyRef,
            ArmId::M3Ref,
            &summary.m5_heavy_ref_minus_m3_ref,
        ),
        (
            ArmId::M4FortressV3,
            ArmId::M4Ref,
            &summary.m4_fortress_v3_minus_m4_ref,
        ),
        (ArmId::M4TargetV3, ArmId::M4Ref, &summary.m4_v3_minus_m4_ref),
        (ArmId::M4TargetV4, ArmId::M4Ref, &summary.m4_v4_minus_m4_ref),
        (
            ArmId::M4Target01,
            ArmId::M4Ref,
            &summary.m4_t01_minus_m4_ref,
        ),
        (
            ArmId::M4Target01,
            ArmId::M4TargetV3,
            &summary.m4_t01_minus_m4_v3,
        ),
        (
            ArmId::M4TargetV3,
            ArmId::M4FortressV3,
            &summary.m4_v3_minus_m4_fortress_v3,
        ),
        (
            ArmId::M4TargetV4,
            ArmId::M4FortressV3,
            &summary.m4_v4_minus_m4_fortress_v3,
        ),
        (
            ArmId::M4TargetV4,
            ArmId::M4TargetV3,
            &summary.m4_v4_minus_m4_v3,
        ),
        (
            ArmId::M4Manual,
            ArmId::M4Ref,
            &summary.m4_manual_minus_m4_ref,
        ),
        (
            ArmId::M4Manual,
            ArmId::M4FortressV3,
            &summary.m4_manual_minus_m4_fortress_v3,
        ),
        (ArmId::M4Ref, ArmId::M3Ref, &summary.m4_ref_minus_m3_ref),
        (
            ArmId::M4FortressV3,
            ArmId::M3CycleV2,
            &summary.m4_fortress_v3_minus_m3_v2,
        ),
    ];
    check(diffs.len() == 29, "must assert all 29 causal differentials")?;
    for (arm_a, arm_b, dvec) in diffs {
        check(dvec.len() == 4, "each differential must cover 4 tiers")?;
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
                "causal differential arithmetic mismatch",
            )?;
        }
    }
    for txt in [
        fs::read_to_string(dir.0.join("summary_all.json"))?,
        fs::read_to_string(dir.0.join("latest_state.json"))?,
        fs::read_to_string(&live_path)?,
    ] {
        for tok in ["M1", "CycleV1", "CycleV3", "CycleFlushV3"] {
            check(!txt.contains(tok), &format!("purged token {tok} found"))?;
        }
    }
    Ok(())
}

#[test]
fn test_2_target01_pure_ref_defenses_010_007_taker_gate_net50_50_0pos_noloop() -> TestResult {
    // (A) Exact 1:1 pure-Ref policy contracts for all 3 Target01 arms
    for (arm, label, vdir, syms) in [
        (
            ArmId::M3Target01,
            "M3_TARGET_01",
            "M3_Target01",
            M3_11.as_slice(),
        ),
        (
            ArmId::M5HeavyTarget01,
            "M5_HEAVY_TARGET_01",
            "M5_Heavy_Target01",
            M5_HEAVY_17.as_slice(),
        ),
        (
            ArmId::M4Target01,
            "M4_TARGET_01",
            "M4_Target01",
            UNIVERSE_18.as_slice(),
        ),
    ] {
        let p = policy_for(arm);
        check(
            p.spec().name == label
                && p.vault_dir_name() == vdir
                && p.allowed_symbols() == syms
                && p.max_entry_sigma_60s_bps().is_none()
                && p.stub_hyper_cap_wop_scaled().is_none()
                && !p.uses_storm_shield_a24()
                && !p.uses_dir_drift_exp05()
                && p.cycle_flush_variant().is_none()
                && p.uses_emergency_pruning_2a_2b()
                && !p.uses_treasury_option_a_plus()
                && p.target_cycle_sweeps_vault()
                && p.target_cycle_bps_for_tier(CapitalTier::tier100()) == Some(10)
                && p.target_cycle_bps_for_tier(CapitalTier::tier200()) == Some(10)
                && p.target_cycle_bps_for_tier(CapitalTier::tier1000()) == Some(7)
                && p.target_cycle_bps_for_tier(CapitalTier::tier2000()) == Some(7),
            &format!("{arm:?}: Target01 Ref policy contract mismatch"),
        )?;
    }

    // (B) TargetCycleController with sweep_to_vault = true (NET_50_50): taker-fee gate + 50% vault sweep
    for (tier, target_bps) in [
        (CapitalTier::tier200(), 10_i64),
        (CapitalTier::tier1000(), 7),
    ] {
        let w0 = tier.initial_wallet_e8();
        let mut ledger = PortfolioLedger::new(ArmId::M4Target01, tier);
        let mut ctrl = TargetCycleController::new(w0, target_bps, SEC).with_sweep_to_vault(true);
        let mut books: BTreeMap<String, (i64, i64)> = BTreeMap::new();
        let mut fifo = FifoDualClockEngine::new(0.0);
        let mut green_tp = BTreeMap::new();
        let mut taker_sent = BTreeSet::new();
        let sig_eng = SignalEngine::default();
        books.insert("SOLUSDT".into(), (100 * E8, 100 * E8 + 100_000));
        let qty = if tier == CapitalTier::tier200() {
            E8
        } else {
            5 * E8
        };
        ledger.apply_entry_fill("SOLUSDT", Side::Long, 100 * E8, qty, false, 10 * SEC)?;

        let target_e8 = TargetCycleController::compute_target_e8(w0, w0, target_bps);
        let mut blocked_bid = None;
        for step_sub_bp in 10..500 {
            let bid = 100 * E8 + step_sub_bp * 100_000;
            books.insert("SOLUSDT".into(), (bid, bid + 100_000));
            let (e_real, _, _) =
                TargetCycleController::compute_realizable_equity_e8(&ledger, &books)?;
            let gross_raw =
                ledger.wallet_e8 + i128::from(qty) * i128::from(bid - 100 * E8) / E8_128;
            if gross_raw >= target_e8 && e_real < target_e8 {
                blocked_bid = Some(bid);
                break;
            }
        }
        let bid_gate = blocked_bid.ok_or("failed to bracket taker fee gate")?;
        books.insert("SOLUSDT".into(), (bid_gate, bid_gate + 100_000));
        let pre = ctrl.step(
            (30 * SEC, 30 * SEC),
            &mut ledger,
            &books,
            &mut fifo,
            &mut green_tp,
            &mut taker_sent,
            &sig_eng,
            |_, _| Ok(()),
        )?;
        check(
            pre.is_none() && ctrl.state.cycles_completed == 0 && ledger.positions.len() == 1,
            "Target01 MUST NOT fire when gross >= threshold but net post-taker < threshold",
        )?;

        let bid_fire = bid_gate + 10_000_000;
        books.insert("SOLUSDT".into(), (bid_fire, bid_fire + 100_000));
        let ev = ctrl
            .step(
                (35 * SEC, 35 * SEC),
                &mut ledger,
                &books,
                &mut fifo,
                &mut green_tp,
                &mut taker_sent,
                &sig_eng,
                |_, _| Ok(()),
            )?
            .ok_or("Target01 expected CycleFlushEvent above taker threshold")?;
        check(
            ev.vault_transfer_e8 > 0
                && ev.vault_locked_after_e8 == ev.vault_transfer_e8
                && ev.drift_e8 == 0
                && ledger.vault_locked_e8() == ev.vault_transfer_e8
                && ctrl.state.vault_locked_e8 == ev.vault_transfer_e8
                && ctrl.state.cycles_completed == 1
                && (ledger.wallet_e8 + ledger.vault_locked_e8()) >= target_e8
                && ev.capital_retained_e8 == ev.net_post_e8.saturating_sub(ev.vault_transfer_e8)
                && ctrl.state.cycle_start_w_op_e8 == ledger.wallet_e8
                && ledger.drift_e8()? == 0,
            "Target01 must sweep 50% NET_50_50 to VaultLocked while keeping drift_e8 == 0",
        )?;

        // Must not re-trigger on repeat flat ticks
        let re_ev = ctrl.step(
            (95 * SEC, 95 * SEC),
            &mut ledger,
            &books,
            &mut fifo,
            &mut green_tp,
            &mut taker_sent,
            &sig_eng,
            |_, _| Ok(()),
        )?;
        check(re_ev.is_none(), "Target01 must not re-trigger in loop")?;
    }

    // (C) E2E 4 tiers: Tier1000/2000 (+0.07%) fire BEFORE Tier100/200 (+0.10%), L2A active, VolCap OFF
    let dir = TempDirGuard::new("target01_e2e_4tiers")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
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

    // +33 bps spot move -> ~+0.08% net equity on 25% position size (above +0.07% T1000/T2000, below +0.10% T100/T200)
    t += 5 * SEC;
    let bid_008 = 100 * E8 + 33_000_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bid_008,
        bid_008 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = ((t / MIN) + 2) * MIN;
    let p_mid = run
        .process_event(&ev_book(
            t,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?
        .ok_or("expected mid pulse at +0.08%")?;
    for s in &p_mid.snapshots {
        if matches!(
            s.arm,
            ArmId::M3Target01 | ArmId::M5HeavyTarget01 | ArmId::M4Target01
        ) {
            let cf = s
                .cycle_flush
                .as_ref()
                .ok_or("missing Target01 cycle_flush")?;
            if s.tier == CapitalTier::tier1000() || s.tier == CapitalTier::tier2000() {
                check(
                    cf.cycles_completed == 1
                        && cf.vault_locked_e8 > 0
                        && s.active_slots == 0
                        && (s.wallet_e8 + cf.vault_locked_e8) > s.tier.initial_wallet_e8(),
                    &format!("{:?}@{:?}: expected +0.07% NET_50_50 flush", s.arm, s.tier),
                )?;
            } else {
                check(
                    cf.cycles_completed == 0 && cf.vault_locked_e8 == 0 && s.active_slots == 1,
                    &format!(
                        "{:?}@{:?}: must HOLD below +0.10% (net ~+0.08%)",
                        s.arm, s.tier
                    ),
                )?;
            }
        }
    }

    // Push further to +55 bps -> Tier100 & Tier200 (+0.10%) also flush with NET_50_50 vault sweep
    t += 5 * SEC;
    let bid_014 = 100 * E8 + 55_000_000;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bid_014,
        bid_014 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "Target01 E2E drift != 0")?;
    for p in &sum.portfolios {
        if matches!(
            p.arm,
            ArmId::M3Target01 | ArmId::M5HeavyTarget01 | ArmId::M4Target01
        ) {
            let cf = p.cycle_flush.as_ref().ok_or("missing final Target01 cf")?;
            check(
                cf.cycles_completed == 1
                    && cf.vault_locked_e8 > 0
                    && (p.wallet_e8 + cf.vault_locked_e8) > p.tier.initial_wallet_e8()
                    && p.max_abs_drift_e8 == 0,
                &format!(
                    "{:?}@{:?} final Target01 NET_50_50 invariant failed",
                    p.arm, p.tier
                ),
            )?;
        }
    }

    // (D) Zero-open-positions edge case on M3Target01 Tier100 after TakeProfitSv + calm ticks no loop
    let dir0 = TempDirGuard::new("target01_0pos")?;
    let mut r0 = AblationRunner::with_tiers(0.0, 1, &[CapitalTier::tier100()]);
    r0.enable_vaults(&dir0.0)?;
    seed_24_specs_and_books(&mut r0, 100)?;
    let mut t0 = 10 * SEC;
    let mut flushed0 = false;
    for _ in 0..10 {
        t0 = open_pos_causal(
            &mut r0,
            t0,
            "SOLUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t0 += 2 * SEC;
        let tp_px = 100 * E8 + (100 * E8 * 17) / 10_000;
        r0.process_event(&ev_trade(
            t0,
            "SOLUSDT",
            Side::Long,
            tp_px + 100_000,
            10_000 * E8,
        ))?;
        t0 += 2 * SEC;
        if let Some(p) = r0.process_event(&ev_book(
            t0,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))? {
            if p.snapshots.iter().any(|s| {
                s.arm == ArmId::M3Target01
                    && s.cycle_flush
                        .as_ref()
                        .is_some_and(|c| c.cycles_completed >= 1)
            }) {
                flushed0 = true;
                break;
            }
        }
        t0 += 5 * SEC;
    }
    check(
        flushed0,
        "M3Target01 Tier100 must flush cleanly at +0.10% with 0 open positions",
    )?;
    for k in 1..=3 {
        r0.process_event(&ev_book(
            t0 + k * MIN,
            "SOLUSDT",
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }
    let s0 = r0.finish(0)?;
    check(s0.global_max_abs_drift_e8 == 0, "0-pos edge drift != 0")?;
    let evs = read_jsonl_values(&dir0.0.join("M3_Target01").join("events.jsonl"))?;
    let cfs: Vec<_> = evs
        .iter()
        .filter(|e| e["event_type"] == "cycle_flush")
        .collect();
    check(
        cfs.len() == 1
            && cfs[0]["reds_closed"] == 0
            && cfs[0]["taker_fills"] == 0
            && cfs[0]["vault_transfer_e8"].as_i64().unwrap_or(0) > 0
            && cfs[0]["vault_locked_after_e8"] == cfs[0]["vault_transfer_e8"]
            && cfs[0]["drift_e8"] == 0,
        "Target01 0-pos CycleFlush NET_50_50 event invariants failed",
    )?;
    Ok(())
}

#[test]
fn test_3_fondo_1_5_accumulation_hard_lock_reimbursement_and_green_cycle_flush() -> TestResult {
    // Direct helper coverage check
    check(
        check_close_covered(-150, 200) == Ok(150)
            && check_close_covered(-201, 200) == Err(1)
            && check_close_covered(0, 0) == Ok(0)
            && check_close_covered(500, 0) == Ok(0),
        "check_close_covered boundary mismatch",
    )?;

    let dir = TempDirGuard::new("fondo_1_5_e2e")?;
    let cmd_dir = dir.0.join("cmds");
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Wins 1..4 on SOLUSDT stay 100% in OpWallet (manual_reserve_e8 == 0, mod5 == 1..4)
    let mut t = 10 * SEC;
    let mut prev_latest_wallet = 0_i128;
    let mut prev_realized = 0_i128;
    for w in 1_u8..=4 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        t = ((t / MIN) + 2) * MIN;
        let pulse = run
            .process_event(&ev_book(
                t,
                ORACLE_SYMBOL,
                50_000 * E8,
                50_001 * E8,
                1_000 * E8,
                1_000 * E8,
            ))?
            .ok_or("expected pulse after win")?;
        check(
            pulse.snapshots.iter().all(|s| s.max_abs_drift_e8 == 0),
            "win pulse drift != 0",
        )?;
        let latest: VaultLatestState =
            serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
        let lm: Value = serde_json::from_str(&fs::read_to_string(&live_path)?)?;
        let lm_ports = lm["portfolios"].as_array().ok_or("lm portfolios")?;
        for s in &latest.snapshots {
            if s.arm == ArmId::M4Manual {
                check(
                    s.manual_reserve_e8 == 0
                        && s.manual_win_mod5 == w
                        && s.wallet_e8 > prev_latest_wallet,
                    &format!("win {w} must keep 100% in OpWallet with mod5={w}"),
                )?;
                prev_latest_wallet = s.wallet_e8;
                prev_realized = s.realized_net_e8;
            } else if s.arm.is_manual() {
                check(
                    s.manual_reserve_e8 == 0 && s.manual_win_mod5 == w,
                    &format!("manual arm {:?} win {w} must keep mod5={w}", s.arm),
                )?;
            } else {
                check(
                    s.manual_reserve_e8 == 0 && s.manual_win_mod5 == 0,
                    "non-manual arm must keep zero manual_reserve",
                )?;
            }
        }
        let m4_lm = lm_ports
            .iter()
            .find(|p| p["arm"] == "M4Manual")
            .ok_or("missing M4Manual in live_matrix")?;
        check(
            m4_lm["manual_reserve_e8"] == 0 && m4_lm["manual_win_mod5"] == u64::from(w),
            "live_matrix win 1..4 mismatch",
        )?;
    }

    // Win 5 transfers 100% of 5th net win into manual_reserve_e8 leaving OpWallet at win-4 level
    t += 5 * SEC;
    t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    t = ((t / MIN) + 2) * MIN;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let latest_w5: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let m4_w5 = latest_w5
        .snapshots
        .iter()
        .find(|s| s.arm == ArmId::M4Manual)
        .ok_or("missing M4Manual at w5")?;
    let net_win5 = m4_w5.realized_net_e8 - prev_realized;
    let vl_w5 = m4_w5.cycle_flush.as_ref().map_or(0, |c| c.vault_locked_e8);
    check(
        net_win5 > 0
            && m4_w5.manual_win_mod5 == 0
            && m4_w5.manual_reserve_e8 == net_win5
            && m4_w5.wallet_e8 == prev_latest_wallet
            && (m4_w5.wallet_e8 + vl_w5 + m4_w5.manual_reserve_e8 - m4_w5.tier.initial_wallet_e8()
                == m4_w5.realized_net_e8)
            && m4_w5.max_abs_drift_e8 == 0,
        "5th win deposit into manual_reserve_e8 & accounting identity failed",
    )?;
    let res5 = m4_w5.manual_reserve_e8;

    // Open covered red (AAVEUSDT -1 bp -> loss < res5) AND uncovered red (SOLUSDT -400 bps -> loss > res5)
    t += 10 * SEC;
    t = open_pos_causal(
        &mut run,
        t,
        "AAVEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t += 10 * SEC;
    t = open_pos_causal(
        &mut run,
        t,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t += 5 * SEC;
    run.process_event(&ev_book(
        t,
        "AAVEUSDT",
        99_990_000 * 100,
        99_991_000 * 100,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        96 * E8,
        96 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Advance 2h across ORACLE_SYMBOL -> ZERO automatic closes even for covered red AAVEUSDT!
    t = ((t / MIN) + 120) * MIN;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let latest_open: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let aave_view = latest_open
        .open_positions
        .iter()
        .find(|p| p.arm == ArmId::M4Manual && p.symbol == "AAVEUSDT")
        .ok_or("AAVEUSDT must remain open with zero auto-close")?;
    let sol_view = latest_open
        .open_positions
        .iter()
        .find(|p| p.arm == ArmId::M4Manual && p.symbol == "SOLUSDT")
        .ok_or("SOLUSDT must remain open")?;
    let loss_c = aave_view.close_cost_taker_e8.ok_or("aave close_cost")?;
    let loss_u = sol_view.close_cost_taker_e8.ok_or("sol close_cost")?;
    check(
        loss_c > 0
            && loss_c <= res5
            && aave_view.reserve_covered == Some(true)
            && aave_view.reserve_shortfall_e8 == Some(0)
            && loss_u > res5
            && sol_view.reserve_covered == Some(false)
            && sol_view.reserve_shortfall_e8 == Some(loss_u - res5),
        &format!(
            "latest_state open_positions F1/5 coverage annotations mismatch: loss_c={loss_c}, loss_u={loss_u}, res5={res5}, aave_cov={:?}, aave_short={:?}, sol_cov={:?}, sol_short={:?}",
            aave_view.reserve_covered,
            aave_view.reserve_shortfall_e8,
            sol_view.reserve_covered,
            sol_view.reserve_shortfall_e8
        ),
    )?;
    for non_man in latest_open
        .open_positions
        .iter()
        .filter(|p| !p.arm.is_manual())
    {
        check(
            non_man.close_cost_taker_e8.is_none()
                && non_man.reserve_covered.is_none()
                && non_man.reserve_shortfall_e8.is_none(),
            "non-manual open_positions must omit F1/5 annotations",
        )?;
    }

    // Attempt ManualPositionClose on UNCOVERED red SOLUSDT -> MUST REJECT with zero mutations
    let m4_pre_rej = latest_open
        .snapshots
        .iter()
        .find(|s| s.arm == ArmId::M4Manual)
        .ok_or("missing pre-rej M4Manual")?;
    let op_pre_rej = m4_pre_rej.wallet_e8;
    write_cmd_atomic(
        &cmd_dir,
        "01_rej_sol",
        r#"{"cmd_id":"rej-sol","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Long"}"#,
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
    check(
        !cmd_dir.join("01_rej_sol.json").exists(),
        "rejected cmd file must be deleted",
    )?;
    let evs_rej = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    let rej_ev = evs_rej
        .iter()
        .find(|e| e["event_type"] == "manual_command_rejected" && e["cmd_id"] == "rej-sol")
        .ok_or("missing insufficient_manual_reserve reject event")?;
    check(
        rej_ev["reason"] == "insufficient_manual_reserve"
            && rej_ev["required_reserve_e8"].as_i64().map(i128::from) == Some(loss_u)
            && rej_ev["available_reserve_e8"].as_i64().map(i128::from) == Some(res5),
        "reject payload required/available mismatch",
    )?;
    // Verify typed VaultEventRecord deserialization on all M4_Manual events
    for line in fs::read_to_string(dir.0.join("M4_Manual").join("events.jsonl"))?
        .lines()
        .filter(|l| !l.trim().is_empty())
    {
        let _: VaultEventRecord = serde_json::from_str(line)?;
    }

    // Attempt ManualPositionClose on COVERED red AAVEUSDT -> CLOSES + reimburses exact loss_c
    write_cmd_atomic(
        &cmd_dir,
        "02_ok_aave",
        r#"{"cmd_id":"ok-aave","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"AAVEUSDT","side":"Long"}"#,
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
    let latest_cov: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let m4_cov = latest_cov
        .snapshots
        .iter()
        .find(|s| s.arm == ArmId::M4Manual)
        .ok_or("missing post-covered M4Manual")?;
    let vl_cov = m4_cov.cycle_flush.as_ref().map_or(0, |c| c.vault_locked_e8);
    check(
        !latest_cov
            .open_positions
            .iter()
            .any(|p| p.arm == ArmId::M4Manual && p.symbol == "AAVEUSDT")
            && latest_cov
                .open_positions
                .iter()
                .any(|p| p.arm == ArmId::M4Manual && p.symbol == "SOLUSDT")
            && m4_cov.wallet_e8 == op_pre_rej
            && m4_cov.manual_reserve_e8 == res5 - loss_c
            && m4_cov.max_abs_drift_e8 == 0
            && (m4_cov.wallet_e8 + vl_cov + m4_cov.manual_reserve_e8
                - m4_cov.tier.initial_wallet_e8()
                == m4_cov.realized_net_e8),
        "covered close must leave OpWallet exact to the satoshi and deduct loss_c from F1/5",
    )?;
    let evs_cov = read_jsonl_values(&dir.0.join("M4_Manual").join("events.jsonl"))?;
    let ack_ev = evs_cov
        .iter()
        .find(|e| e["event_type"] == "manual_command_ack" && e["cmd_id"] == "ok-aave")
        .ok_or("missing manual_command_ack ok-aave")?;
    check(
        ack_ev["reserve_reimbursed_e8"].as_i64().map(i128::from) == Some(loss_c)
            && ack_ev["manual_reserve_after_e8"].as_i64().map(i128::from) == Some(res5 - loss_c),
        "manual_command_ack reserve fields mismatch",
    )?;
    // Verify 30m cooldown on AAVEUSDT Long blocks immediate same-side reentry
    let t_cd = t + 20 * SEC;
    let t_cd_end = open_pos_causal(
        &mut run,
        t_cd,
        "AAVEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let t_cd_pulse = ((t_cd_end / MIN) + 2) * MIN;
    run.process_event(&ev_book(
        t_cd_pulse,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let latest_cd: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let lm_cd: Value = serde_json::from_str(&fs::read_to_string(&live_path)?)?;
    let m4_cd = lm_cd["portfolios"]
        .as_array()
        .ok_or("ports")?
        .iter()
        .find(|p| p["arm"] == "M4Manual")
        .ok_or("missing M4Manual in lm_cd")?;
    check(
        m4_cd["active_slots"] == 1
            && !latest_cd
                .open_positions
                .iter()
                .any(|op| op.arm == ArmId::M4Manual && op.symbol == "AAVEUSDT"),
        "AAVEUSDT Long must stay blocked by 30m manual cooldown",
    )?;

    // ManualCycleFlush executes independently (not blocked by insufficient F1/5) & preserves F1/5 intact
    let res_before_cf = res5 - loss_c;
    write_cmd_atomic(
        &cmd_dir,
        "03_cf",
        r#"{"cmd_id":"cf-1","arm":"M4Manual","tier":"Tier200","action":"ManualCycleFlush"}"#,
    )?;
    t = t_cd_pulse + 30 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let latest_cf: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    let m4_cf = latest_cf
        .snapshots
        .iter()
        .find(|s| s.arm == ArmId::M4Manual)
        .ok_or("missing post-cf M4Manual")?;
    check(
        m4_cf.active_slots == 0
            && m4_cf.manual_reserve_e8 == res_before_cf
            && m4_cf
                .cycle_flush
                .as_ref()
                .is_some_and(|c| c.cycles_completed == 1)
            && m4_cf.max_abs_drift_e8 == 0,
        "ManualCycleFlush must remain independent and preserve manual_reserve_e8 intact",
    )?;
    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "F1/5 E2E drift != 0")?;
    let m4_trs = read_vault_trades(&dir.0, "M4_Manual")?;
    check(
        m4_trs
            .iter()
            .any(|tr| tr.symbol == "AAVEUSDT" && tr.exit_reason == ExitReason::ManualPositionClose)
            && m4_trs
                .iter()
                .any(|tr| tr.symbol == "SOLUSDT" && tr.exit_reason == ExitReason::ManualCycleFlush),
        "M4_Manual trades must record ManualPositionClose & ManualCycleFlush",
    )?;

    // Green close with manual_reserve_e8 == 0 must SUCCEED without spending F1/5
    let dir_g = TempDirGuard::new("fondo_green_zero")?;
    let cmd_g = dir_g.0.join("cmds");
    let mut rg = AblationRunner::with_tiers(0.0, 60, &[CapitalTier::tier200()]);
    rg.enable_vaults(&dir_g.0)?;
    rg.enable_manual_cmd_dir(&cmd_g)?;
    seed_24_specs_and_books(&mut rg, 100)?;
    let tg = open_pos_causal(
        &mut rg,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    rg.process_event(&ev_book(
        tg + 2 * SEC,
        "SOLUSDT",
        101 * E8,
        101 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    write_cmd_atomic(
        &cmd_g,
        "01_green",
        r#"{"cmd_id":"green-0","arm":"M4Manual","tier":"Tier200","action":"ManualPositionClose","symbol":"SOLUSDT","side":"Long"}"#,
    )?;
    rg.process_event(&ev_book(
        tg + 4 * SEC,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let latest_g: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir_g.0.join("latest_state.json"))?)?;
    check(
        !latest_g
            .open_positions
            .iter()
            .any(|p| p.arm == ArmId::M4Manual && p.symbol == "SOLUSDT")
            && rg.finish(0)?.global_max_abs_drift_e8 == 0,
        "green close must succeed even with manual_reserve_e8 == 0",
    )?;
    Ok(())
}

#[test]
fn test_4_bg01_16_arms_tier100_size_of_and_live_matrix_64_contract() -> TestResult {
    check(
        size_of::<ManualReserveState>() == 64 && size_of::<[Bg01ArmTray; 16]>() <= 327_680,
        "V4.3-I struct size bounds failed",
    )?;
    let dir = TempDirGuard::new("bg01_16arms")?;
    let live_path = dir.0.join("live_matrix.json");
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&dir.0, false)?;
    run.enable_live_matrix(&live_path, 1)?;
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
    check(sum.global_max_abs_drift_e8 == 0, "BG-01 16-arm drift != 0")?;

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

    let lm: Value = serde_json::from_str(&fs::read_to_string(&live_path)?)?;
    let ports = lm["portfolios"].as_array().ok_or("lm portfolios")?;
    check(
        sum.m_cum_ref == 344
            && sum.portfolios.len() == 64
            && sum.m4_t01_minus_m4_ref.len() == 4
            && lm["m_cum_ref"] == 344
            && lm["global_max_abs_drift_e8"] == 0
            && ports.len() == 64,
        "live_matrix 64/344 and summary 64/344 mismatch",
    )?;
    for p in ports {
        let op = p["op_wallet_e8"].as_i64().map(i128::from).ok_or("op")?;
        let upnl = p["upnl_e8"].as_i64().map(i128::from).ok_or("upnl")?;
        let vl = p["vault_locked_e8"].as_i64().map(i128::from).ok_or("vl")?;
        let mr = p["manual_reserve_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("mr")?;
        let eq = p["e_total_mtm_e8"].as_i64().map(i128::from).ok_or("eq")?;
        check(
            eq == op + upnl + vl + mr
                && p.get("manual_reserve_usd").is_some()
                && p.get("manual_win_mod5").is_some(),
            "live_matrix portfolio reserve contract mismatch",
        )?;
    }
    Ok(())
}
