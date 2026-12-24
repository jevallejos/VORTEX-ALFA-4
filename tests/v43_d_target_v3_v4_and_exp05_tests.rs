#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::collections::{BTreeMap, BTreeSet};
use std::error::Error;
use std::fs;
use std::mem::size_of;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};

use vortex_alfa::application::ablation_bg01_tracker::Bg01ArmTray;
use vortex_alfa::application::ablation_dir_drift::{
    DirDriftDecision, DirDriftSample, DirDriftSymbolState, DirDriftTracker, DIR_DRIFT_BUCKET_NS,
    FSM_REL_BPS, FSM_TRIG_BPS, FSM_WARMUP_MIN, MAX_DIR_DRIFT_SYMS,
};
use vortex_alfa::application::ablation_fifo::{
    FifoDualClockEngine, OrderIntent, OrderRequest, WireAction,
};
use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_runner::{AblationRunner, AblationSummary, M_CUM_REF};
use vortex_alfa::application::ablation_target_cycle::{TargetCycleController, TargetCycleState};
use vortex_alfa::application::ablation_vault_types::{
    VaultLatestState, VaultRegimeRecord, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::universes::{
    all_v43_tradeable_union, M3_11, M5_HEAVY_17, ORACLE_SYMBOL, UNIVERSE_18,
};
use vortex_alfa::domain::arms::{active_arm_registry, policy_for, ACTIVE_ARMS};
use vortex_alfa::domain::cycle_flush::{CycleFlushVariant, CyclePhase};
use vortex_alfa::domain::signals::ablation_signals::SignalEngine;
use vortex_alfa::domain::signals::ablation_types::{
    ArmId, CapitalTier, ExitReason, LiveEvent, OPERABLE_SYMBOLS,
};
use vortex_alfa::domain::stats::t_crit_holm;
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;

const _: () = assert!(size_of::<DirDriftSample>() == 16);
const _: () = assert!(size_of::<DirDriftDecision>() == 16);
const _: () = assert!(size_of::<DirDriftSymbolState>() == 5_824);
const _: () = assert!(size_of::<[DirDriftSymbolState; MAX_DIR_DRIFT_SYMS]>() == 139_776);
const _: () = assert!(size_of::<DirDriftTracker>() <= 32);
const _: () = assert!(size_of::<TargetCycleState>() == 128);
const _: () = assert!(size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43d_{tag}_{}_{seq}", std::process::id()));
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
    let bq0 = 1_000 * E8;
    let bq1 = 5_000 * E8;
    let jump = px / 500;
    let obump = px / 250;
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

fn read_jsonl_values(path: &std::path::Path) -> Result<Vec<serde_json::Value>, Box<dyn Error>> {
    let raw = fs::read_to_string(path)?;
    raw.lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<serde_json::Value>(l).map_err(Into::into))
        .collect()
}

fn read_vault_trades(
    vault_dir: &std::path::Path,
    vdir: &str,
) -> Result<Vec<VaultTradeRecord>, Box<dyn Error>> {
    let raw = fs::read_to_string(vault_dir.join(vdir).join("trades.jsonl"))?;
    raw.lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str::<VaultTradeRecord>(l).map_err(Into::into))
        .collect()
}

/// Independent exact port of `mod_exp05_fsm.py` for 1:1 parity checks.
struct PyExp05Ref {
    samples: Vec<(i64, i64)>,
    block_short: bool,
    block_long: bool,
}

impl PyExp05Ref {
    fn new() -> Self {
        Self {
            samples: Vec::new(),
            block_short: false,
            block_long: false,
        }
    }

    fn step_closed(&mut self, minute_bucket: i64, mid_e8: i64) -> (bool, bool, bool) {
        if minute_bucket < 0
            || mid_e8 <= 0
            || self
                .samples
                .last()
                .is_some_and(|&(b, _)| minute_bucket <= b)
        {
            return (false, self.block_long, self.block_short);
        }
        self.samples.push((minute_bucket, mid_e8));
        if self.samples.len() > 361 {
            let drain = self.samples.len() - 361;
            self.samples.drain(0..drain);
        }
        let first_b = self.samples.first().map_or(minute_bucket, |&(b, _)| b);
        if self.samples.len() < 2 || minute_bucket - first_b < FSM_WARMUP_MIN {
            self.block_short = false;
            self.block_long = false;
            return (false, false, false);
        }
        let target_b = minute_bucket - FSM_WARMUP_MIN;
        let Some(&(_, prev_mid)) = self
            .samples
            .iter()
            .rev()
            .skip(1)
            .find(|&&(b, _)| b <= target_b)
        else {
            self.block_short = false;
            self.block_long = false;
            return (false, false, false);
        };
        let lhs = (i128::from(mid_e8) - i128::from(prev_mid)) * 10_000;
        let prev = i128::from(prev_mid);
        let trig = i128::from(FSM_TRIG_BPS) * prev;
        let rel = i128::from(FSM_REL_BPS) * prev;
        self.block_short = if lhs >= trig {
            true
        } else {
            self.block_short && lhs > rel
        };
        self.block_long = if lhs <= -trig {
            true
        } else {
            self.block_long && lhs < -rel
        };
        (true, self.block_long, self.block_short)
    }
}

#[test]
fn test_1_canonical_16x4_matrix_universes_mcum344_and_zero_purged_leakage() -> TestResult {
    let reg = active_arm_registry();
    check(
        ArmId::COUNT == 16 && ArmId::ALL.len() == 16 && ACTIVE_ARMS.len() == 16 && reg.len() == 16,
        "canonical matrix must expose exactly 16 arms",
    )?;
    check(M_CUM_REF == 344, "M_CUM_REF must equal 344")?;
    let tc = t_crit_holm(M_CUM_REF)?;
    check(
        (tc - 4.1806).abs() < 0.0002,
        &format!("t_crit_holm(344) mismatch: {tc}"),
    )?;

    let union = all_v43_tradeable_union();
    check(
        M3_11.len() == 11
            && !M3_11.contains(&"PENDLEUSDT")
            && M5_HEAVY_17.len() == 17
            && UNIVERSE_18.len() == 18
            && union.len() == 23
            && OPERABLE_SYMBOLS.len() == 11
            && OPERABLE_SYMBOLS == M3_11
            && !union.contains(&ORACLE_SYMBOL),
        "24-symbol universe counts or ORACLE isolation mismatch",
    )?;

    let expected = [
        (ArmId::M3Ref, "M3_Ref", None, None, false, false),
        (ArmId::M3CycleV2, "M3_CycleV2", None, None, false, false),
        (
            ArmId::M3TargetV3,
            "M3_TargetV3",
            Some(100),
            Some(100),
            false,
            false,
        ),
        (
            ArmId::M3Target01,
            "M3_Target01",
            Some(10),
            Some(7),
            false,
            false,
        ),
        (ArmId::M3Manual, "M3_Manual", None, None, false, false),
        (ArmId::M5HeavyRef, "M5_Heavy_Ref", None, None, false, false),
        (
            ArmId::M5HeavyCycleV2,
            "M5_Heavy_CycleV2",
            None,
            None,
            false,
            false,
        ),
        (
            ArmId::M5HeavyTargetV3,
            "M5_Heavy_TargetV3",
            Some(100),
            Some(100),
            false,
            false,
        ),
        (
            ArmId::M5HeavyTarget01,
            "M5_Heavy_Target01",
            Some(10),
            Some(7),
            false,
            false,
        ),
        (ArmId::M5Manual, "M5_Manual", None, None, false, false),
        (ArmId::M4Ref, "M4_Ref", None, None, false, false),
        (
            ArmId::M4FortressV3,
            "M4_FortressV3",
            None,
            None,
            true,
            false,
        ),
        (
            ArmId::M4TargetV3,
            "M4_TargetV3",
            Some(100),
            Some(100),
            true,
            true,
        ),
        (
            ArmId::M4TargetV4,
            "M4_TargetV4",
            Some(300),
            Some(100),
            true,
            true,
        ),
        (
            ArmId::M4Target01,
            "M4_Target01",
            Some(10),
            Some(7),
            false,
            false,
        ),
        (ArmId::M4Manual, "M4_Manual", None, None, true, true),
    ];

    for (idx, &(arm, exp_vdir, t_small, t_large, exp_storm, exp_drift)) in
        expected.iter().enumerate()
    {
        let pol = policy_for(arm);
        let is_ref = matches!(arm, ArmId::M3Ref | ArmId::M5HeavyRef | ArmId::M4Ref);
        let is_t01 = matches!(
            arm,
            ArmId::M3Target01 | ArmId::M5HeavyTarget01 | ArmId::M4Target01
        );
        check(
            reg[idx].spec().id == arm && ArmId::ALL[idx] == arm,
            "canonical order M3 -> M5 -> M4 mismatch",
        )?;
        check(
            pol.vault_dir_name() == exp_vdir
                && !exp_vdir.contains("M1")
                && !exp_vdir.contains("CycleV1")
                && !exp_vdir.contains("CycleV3")
                && !exp_vdir.contains("CycleFlushV3"),
            &format!("purged token leaked in vault dir {exp_vdir}"),
        )?;
        check(
            pol.target_cycle_bps_for_tier(CapitalTier::tier100()) == t_small
                && pol.target_cycle_bps_for_tier(CapitalTier::tier200()) == t_small
                && pol.target_cycle_bps_for_tier(CapitalTier::tier1000()) == t_large
                && pol.target_cycle_bps_for_tier(CapitalTier::tier2000()) == t_large,
            &format!("{arm:?}: tier-differentiated target_cycle_bps mismatch"),
        )?;
        check(
            pol.uses_storm_shield_a24() == exp_storm && pol.uses_dir_drift_exp05() == exp_drift,
            &format!("{arm:?}: StormShield / DirDrift policy mismatch"),
        )?;
        if is_ref {
            check(
                pol.uses_treasury_option_a_plus()
                    && pol.uses_emergency_pruning_2a_2b()
                    && pol.stub_hyper_cap_wop_scaled().is_none()
                    && pol.max_entry_sigma_60s_bps().is_none(),
                &format!("{arm:?}: Ref invariant failed"),
            )?;
        } else if is_t01 {
            check(
                !pol.uses_treasury_option_a_plus()
                    && pol.target_cycle_sweeps_vault()
                    && pol.uses_emergency_pruning_2a_2b()
                    && pol.stub_hyper_cap_wop_scaled().is_none()
                    && pol.max_entry_sigma_60s_bps().is_none(),
                &format!("{arm:?}: Target01 base-Ref invariant failed"),
            )?;
        } else {
            check(
                !pol.uses_treasury_option_a_plus()
                    && !pol.uses_emergency_pruning_2a_2b()
                    && pol.stub_hyper_cap_wop_scaled() == Some(120_000)
                    && pol.max_entry_sigma_60s_bps() == Some(120.0),
                &format!("{arm:?}: non-Ref V4.3 policy invariant failed"),
            )?;
        }
    }

    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    seed_24_specs_and_books(&mut run, 100)?;
    let _t = push_long_tp_win(&mut run, 10 * SEC, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    let summary: AblationSummary = run.finish(0)?;
    check(
        summary.m_cum_ref == 344
            && summary.specs_loaded == 24
            && summary.portfolios.len() == 64
            && summary.global_max_abs_drift_e8 == 0,
        "16x4 summary count / M_CUM_REF=344 / drift mismatch",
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
        "all 29 causal diff pairs must hold 4 tiers",
    )?;
    Ok(())
}

#[test]
fn test_2a_target_cycle_controller_taker_fee_gate_carveout_net5050_noloop() -> TestResult {
    let tier = CapitalTier::tier1000(); // W0 = $1000 = 100_000_000_000 e8
    let w0 = tier.initial_wallet_e8();
    let mut ledger = PortfolioLedger::new(ArmId::M4TargetV3, tier);
    let mut ctrl = TargetCycleController::new(w0, 100, SEC); // +1.0% = $10 = 1_000_000_000 e8
    let mut books: BTreeMap<String, (i64, i64)> = BTreeMap::new();
    let mut fifo = FifoDualClockEngine::new(0.0);
    let mut green_tp = BTreeMap::new();
    let mut taker_sent = BTreeSet::new();
    let sig_eng = SignalEngine::default();
    for sym in ["SOLUSDT", "DOGEUSDT", "ADAUSDT", "AVAXUSDT"] {
        books.insert(sym.into(), (100 * E8, 100 * E8 + 100_000));
        fifo.on_book(
            sym,
            SEC,
            SEC,
            &[[100 * E8, 1_000 * E8]],
            &[[100 * E8 + 100_000, 1_000 * E8]],
        );
    }

    // Record genuine isolated liquidation debt FIRST on an auxiliary symbol so drift stays 0.
    ledger.apply_entry_fill("ETHUSDT", Side::Long, 100 * E8, E8, false, 5 * SEC)?;
    let liq_lc = ledger
        .apply_exit_fill(
            "ETHUSDT",
            98 * E8,
            E8,
            true,
            8 * SEC,
            ExitReason::IsolatedLiquidation,
        )?
        .ok_or("expected IsolatedLiquidation close record")?;
    let exp_liq_debt = (-liq_lc.record.net_e8).max(0);
    ctrl.on_trade_closed(liq_lc.record.net_e8, ExitReason::IsolatedLiquidation);
    check(
        exp_liq_debt > 200_000_000
            && ctrl.state.liq_debt_e8 == exp_liq_debt
            && ledger.drift_e8()? == 0,
        "liq_debt must record genuine isolated liquidation loss with 0 drift",
    )?;

    // Open 3 positions simultaneously: green (SOLUSDT), mature red (DOGEUSDT), baby <30m red (ADAUSDT)
    // Notional each = $500 (qty = 5 * E8 at px = 100 * E8), plus resting TP Exit & Entry orders on SOLUSDT.
    let qty = 5 * E8;
    ledger.apply_entry_fill("SOLUSDT", Side::Long, 100 * E8, qty, false, 10 * SEC)?;
    ledger.apply_entry_fill("DOGEUSDT", Side::Long, 100 * E8, qty, false, 10 * SEC)?;
    ledger.apply_entry_fill(
        "ADAUSDT",
        Side::Short,
        100 * E8,
        qty,
        false,
        25 * MIN + 10 * SEC,
    )?;
    let _ = fifo.submit(
        WireAction::Place(OrderRequest {
            symbol: "SOLUSDT".into(),
            side: Side::Long,
            price_e8: 98 * E8,
            qty_e8: qty,
            post_only: true,
            intent: OrderIntent::Entry,
        }),
        30 * MIN,
        30 * MIN,
    );
    let _ = fifo.submit(
        WireAction::Place(OrderRequest {
            symbol: "SOLUSDT".into(),
            side: Side::Short,
            price_e8: 110 * E8,
            qty_e8: qty,
            post_only: true,
            intent: OrderIntent::Exit {
                reason: ExitReason::TakeProfitSv,
                tranche_idx: 0,
            },
        }),
        30 * MIN,
        30 * MIN,
    );
    let _ = fifo.on_book(
        "SOLUSDT",
        30 * MIN,
        30 * MIN,
        &[[100 * E8, 1_000 * E8]],
        &[[100 * E8 + 100_000, 1_000 * E8]],
    );
    check(
        fifo.resting_for_symbol("SOLUSDT").len() == 2,
        "pending SOLUSDT maker entry & TP orders must rest in FIFO before flush",
    )?;
    green_tp.insert("SOLUSDT".into(), (1, 100.5));
    taker_sent.insert("SOLUSDT".into());

    // Mature DOGEUSDT down -40 bps -> -$2.00; Baby ADAUSDT up +20 bps on Short -> -$1.00.
    // Total red drag + prior liq debt ($2.00) + entry fees ($0.30).
    books.insert("DOGEUSDT".into(), (99_600_000 * 100, 99_601_000 * 100));
    books.insert("ADAUSDT".into(), (100_190_000 * 100, 100_200_000 * 100));

    // Step 1 (Taker fee gate test): Push SOLUSDT up so raw BBO gross gain BEFORE Taker exit fees
    // reaches ~+$10.10 above W0, while E_realizable (AFTER Taker exit fee ceil across 3 positions) < Target!
    // Taker exit fee across 3x $500 = $1500 * 5.5 bps ~= $0.825.
    // At SOLUSDT bid = 103.05 * E8 (+305 bps -> +$15.25), net before taker fee ~= 100B - 0.20B - 0.03B + 1.525B - 0.20B - 0.10B = +$9.95?
    // Solve bid precisely using compute_realizable_equity_e8 search around 103.00*E8..103.50*E8!
    let target_e8 = TargetCycleController::compute_target_e8(w0, w0, 100);
    let mut below_with_gross_above = None;
    for step_bp in 280..420 {
        let test_bid = 100 * E8 + step_bp * 100_000 * 10; // step_bp bps above $100
        books.insert("SOLUSDT".into(), (test_bid, test_bid + 100_000));
        let (e_real, _, _) = TargetCycleController::compute_realizable_equity_e8(&ledger, &books)?;
        let raw_sol_mtm = i128::from(qty) * i128::from(test_bid - 100 * E8) / E8_128;
        let raw_doge_mtm = i128::from(qty) * i128::from(9_960_000_000 - 100 * E8) / E8_128;
        let raw_ada_mtm = i128::from(qty) * i128::from(100 * E8 - 10_020_000_000) / E8_128;
        let gross_no_taker = ledger.wallet_e8 + raw_sol_mtm + raw_doge_mtm + raw_ada_mtm;
        if gross_no_taker >= target_e8 && e_real < target_e8 {
            below_with_gross_above = Some(test_bid);
            break;
        }
    }
    let test_bid = below_with_gross_above.ok_or("failed to find Taker fee gap price")?;
    books.insert("SOLUSDT".into(), (test_bid, test_bid + 100_000));
    let mut closed = Vec::new();
    let res_pre = ctrl.step(
        (31 * MIN, 31 * MIN),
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
    )?;
    check(
        res_pre.is_none()
            && closed.is_empty()
            && ctrl.state.cycles_completed == 0
            && ledger.positions.len() == 3,
        "MUST NOT trigger flush when raw MTM >= +1% but E_realizable < +1% after Taker fees",
    )?;
    let tel_pre = ctrl.telemetry(&ledger, &books, 31 * MIN)?;
    check(
        tel_pre.cycle_state == CyclePhase::TargetArmed.as_str()
            && tel_pre.cycle_state == "TARGET_ARMED"
            && tel_pre.target_bps == 100,
        "TargetCycle telemetry phase must remain TARGET_ARMED",
    )?;

    // Step 2: Move SOLUSDT bid just above E_realizable >= Target (+100 bps) -> atomic flush ALL
    let flush_bid = test_bid + 2_000 * 100_000; // +20 bps
    books.insert("SOLUSDT".into(), (flush_bid, flush_bid + 100_000));
    let res_flush = ctrl.step(
        (31 * MIN + 5 * SEC, 31 * MIN + 5 * SEC),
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
    )?;
    let ev = res_flush.ok_or("expected TargetMtmAll flush once E_realizable >= target_e8")?;
    check(
        ev.variant == CycleFlushVariant::TargetMtmAll
            && ev.reds_closed == 2
            && ev.green_count_at_flush == 1
            && ev.open_count_at_flush == 3
            && ev.actual_red_cost_e8 > 0
            && ev.taker_fills == 3
            && ev.babies_spared == 0
            && ev.drift_e8 == 0
            && closed.len() == 3
            && ledger.positions.is_empty()
            && green_tp.is_empty()
            && taker_sent.is_empty(),
        "atomic 100% ALL close failed to close green+red+baby or clear pending state",
    )?;
    for lc in &closed {
        check(
            lc.record.exit_reason == ExitReason::CycleTargetFlush
                && lc.record.exit_queue_wait_ms == 0,
            "every Target flush leg must record CycleTargetFlush and exit_queue_wait_ms == 0",
        )?;
    }
    let _ = fifo.on_book(
        "SOLUSDT",
        31 * MIN + 6 * SEC,
        31 * MIN + 6 * SEC,
        &[[flush_bid, 1_000 * E8]],
        &[[flush_bid + 100_000, 1_000 * E8]],
    );
    check(
        fifo.resting_for_symbol("SOLUSDT").is_empty(),
        "pending SOLUSDT maker entry & TP orders must be cancelled during Target flush",
    )?;
    check(
        ev.debt_paid_e8 == exp_liq_debt
            && ev.liq_debt_e8 == 0
            && ev.vault_transfer_e8 == (ev.net_post_e8 - ev.debt_paid_e8) / 2
            && ev.op_wallet_after_e8 >= w0
            && ledger.vault_locked_e8() == ev.vault_transfer_e8,
        "Carve-Out (liq_debt first) + NET_50_50 sweep + W_op >= W0 reconciliation failed",
    )?;

    // Step 3: Next tick with same BBO must NOT loop
    let res_next = ctrl.step(
        (32 * MIN, 32 * MIN),
        &mut ledger,
        &books,
        &mut fifo,
        &mut green_tp,
        &mut taker_sent,
        &sig_eng,
        |_, _| Ok(()),
    )?;
    check(
        res_next.is_none()
            && ctrl.state.cycles_completed == 1
            && ctrl.state.cycle_start_w_op_e8 == ledger.wallet_e8
            && ledger.wallet_e8 > w0
            && ledger.drift_e8()? == 0,
        "must not infinite-loop after flush; W_base must step up to post-sweep wallet",
    )?;
    Ok(())
}

#[test]
fn test_2b_e2e_target_v3_1pct_and_v4_tier_3pct_vs_1pct_with_vaults() -> TestResult {
    let dir = TempDirGuard::new("target_v3_v4_e2e")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Open green (SOLUSDT), mature red (DOGEUSDT), baby <30m red (ADAUSDT) across all 10 arms (all in M3_11),
    // plus submit an unfilled resting maker entry on AVAXUSDT.
    let mut t = open_pos_causal(
        &mut run,
        10 * SEC,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t = open_pos_causal(
        &mut run,
        t + 10 * SEC,
        "DOGEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    t += 35 * MIN; // DOGEUSDT is now mature (>30m)
    t = open_pos_causal(
        &mut run,
        t,
        "ADAUSDT",
        Side::Short,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;

    // Create resting pending order on AVAXUSDT (no Trade fill sent)
    run.process_event(&ev_obbo(
        t + 5 * SEC,
        "AVAXUSDT",
        10_040_000_000,
        10_041_000_000,
    ))?;
    run.process_event(&ev_otrade(
        t + 5 * SEC + 10 * MS,
        "AVAXUSDT",
        Side::Long,
        10_040_000_000,
        500 * E8,
    ))?;
    run.process_event(&ev_book(
        t + 5 * SEC + 20 * MS,
        "AVAXUSDT",
        100 * E8,
        100 * E8 + 100_000,
        5_000 * E8,
        E8,
    ))?;

    // Push DOGEUSDT (-30 bps mature red) and ADAUSDT (-15 bps baby red) without hitting SOLUSDT TP Trades
    t += 10 * SEC;
    run.process_event(&ev_book(
        t,
        "DOGEUSDT",
        99_700_000 * 100,
        99_701_000 * 100,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t,
        "ADAUSDT",
        100_140_000 * 100,
        100_150_000 * 100,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Push SOLUSDT BookL2 to +400 bps (~ +1.09% net MTM equity across all positions & Taker fees)
    // This triggers +1.0% on M3TargetV3, M5HeavyTargetV3, M4TargetV3 (all 4 tiers) & M4TargetV4 (Tier1000/Tier2000),
    // while M4TargetV4 Tier100/Tier200 (+3.0% threshold) MUST HOLD at ~+1.09%!
    t += 5 * SEC;
    let bid_1pct = 104 * E8;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bid_1pct,
        bid_1pct + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = ((t / (60 * SEC)) + 2) * (60 * SEC);
    let p_mid = run
        .process_event(&ev_book(
            t,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?
        .ok_or("expected telemetry pulse after +1% move")?;
    for snap in &p_mid.snapshots {
        let cf = snap.cycle_flush.as_ref();
        match snap.arm {
            ArmId::M3TargetV3 | ArmId::M5HeavyTargetV3 | ArmId::M4TargetV3 => {
                let cfe = cf.ok_or("TargetV3 must carry cycle_flush telemetry")?;
                check(
                    cfe.cycles_completed == 1
                        && snap.active_slots == 0
                        && snap.unrealized_pnl_e8 == 0
                        && cfe.vault_locked_e8 > 0
                        && snap.wallet_e8 > snap.tier.initial_wallet_e8(),
                    &format!(
                        "{:?}@{:?}: expected +1% flush across all slots",
                        snap.arm, snap.tier
                    ),
                )?;
            }
            ArmId::M4TargetV4 => {
                let cfe = cf.ok_or("M4TargetV4 must carry cycle_flush telemetry")?;
                if matches!(snap.tier, t if t == CapitalTier::tier1000() || t == CapitalTier::tier2000())
                {
                    check(
                        cfe.cycles_completed == 1
                            && snap.active_slots == 0
                            && snap.unrealized_pnl_e8 == 0
                            && cfe.vault_locked_e8 > 0,
                        &format!("M4TargetV4@{:?}: expected +1% flush", snap.tier),
                    )?;
                } else {
                    check(
                        cfe.cycles_completed == 0
                            && snap.active_slots == 3
                            && cfe.vault_locked_e8 == 0
                            && cfe.target_bps == 300,
                        &format!(
                            "M4TargetV4@{:?}: must HOLD at ~+1.15% below +3.0% threshold",
                            snap.tier
                        ),
                    )?;
                }
            }
            ArmId::M3Target01 | ArmId::M5HeavyTarget01 | ArmId::M4Target01 => {
                let cfe = cf.ok_or("Target01 must carry cycle_flush telemetry")?;
                check(
                    cfe.cycles_completed == 1
                        && snap.active_slots == 0
                        && snap.unrealized_pnl_e8 == 0
                        && cfe.vault_locked_e8 > 0
                        && snap.wallet_e8 > snap.tier.initial_wallet_e8(),
                    &format!(
                        "{:?}@{:?}: expected Target01 +0.10%/+0.07% flush w/ 50% NET_50_50 vault sweep",
                        snap.arm, snap.tier
                    ),
                )?;
            }
            _ => {
                if let Some(cfe) = cf {
                    check(
                        cfe.cycles_completed == 0 && cfe.cycle_state != "TARGET_ARMED",
                        &format!("{:?}: non-Target arm must not fire TargetMtmAll", snap.arm),
                    )?;
                }
            }
        }
    }

    // Calm repeat BookL2 ticks -> verify ZERO re-trigger loop on flushed portfolios
    for dt in [65 * SEC, 125 * SEC] {
        run.process_event(&ev_book(
            t + dt,
            "SOLUSDT",
            bid_1pct,
            bid_1pct + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }

    // Now push SOLUSDT to +1000 bps (~+3.15% net realizable equity) so M4TargetV4 Tier100 & Tier200 reach +3.0%!
    t += 130 * SEC;
    let bid_3pct = 110 * E8;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        bid_3pct,
        bid_3pct + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let sum: AblationSummary = run.finish(0)?;
    check(
        sum.global_max_abs_drift_e8 == 0,
        "Target E2E finish must have 0 global drift",
    )?;
    for p in &sum.portfolios {
        if matches!(
            p.arm,
            ArmId::M3TargetV3 | ArmId::M5HeavyTargetV3 | ArmId::M4TargetV3 | ArmId::M4TargetV4
        ) {
            let cfe = p
                .cycle_flush
                .as_ref()
                .ok_or("missing final cycle_flush telemetry")?;
            check(
                cfe.cycles_completed == 1
                    && cfe.vault_locked_e8 > 0
                    && p.wallet_e8 >= p.tier.initial_wallet_e8()
                    && p.max_abs_drift_e8 == 0,
                &format!(
                    "{:?}@{:?}: expected cycles_completed==1 & locked vault",
                    p.arm, p.tier
                ),
            )?;
        }
    }

    // Verify vault files (events.jsonl, trades.jsonl, latest_state.json, regime_1m.jsonl)
    let latest_raw = fs::read_to_string(dir.0.join("latest_state.json"))?;
    let sum_all_raw = fs::read_to_string(dir.0.join("summary_all.json"))?;
    let latest: VaultLatestState = serde_json::from_str(&latest_raw)?;
    let sum_all: VaultSummaryAll = serde_json::from_str(&sum_all_raw)?;
    check(
        latest.snapshots.len() == 64
            && latest.global_max_abs_drift_e8 == 0
            && sum_all.arm_vaults.len() == 16
            && sum_all.global_max_abs_drift_e8 == 0,
        "64 snapshots & 16 arm vaults mismatch",
    )?;
    for vdir in [
        "M3_TargetV3",
        "M5_Heavy_TargetV3",
        "M4_TargetV3",
        "M4_TargetV4",
    ] {
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let cf_evs: Vec<_> = evs
            .iter()
            .filter(|e| e["event_type"] == "cycle_flush")
            .collect();
        check(
            cf_evs.len() == 4,
            &format!(
                "{vdir}: expected exactly 4 CycleFlush events (no loop!), got {}",
                cf_evs.len()
            ),
        )?;
        for ce in cf_evs {
            let vt = ce["vault_transfer_e8"].as_i64().ok_or("vt")?;
            let np = ce["net_post_e8"].as_i64().ok_or("np")?;
            let dr = ce["drift_e8"].as_i64().ok_or("dr")?;
            let rc = ce["reds_closed"].as_u64().ok_or("rc")?;
            check(
                ce["variant"] == "TargetMtmAll"
                    && dr == 0
                    && vt == np / 2
                    && rc == 2
                    && ce["green_count_at_flush"] == 1
                    && ce["open_count_at_flush"] == 3
                    && ce["actual_red_cost_e8"].as_i64().is_some_and(|v| v > 0),
                &format!("{vdir}: CycleFlush event invariant failed"),
            )?;
        }
        let trs = read_vault_trades(&dir.0, vdir)?;
        let flush_trs: Vec<_> = trs
            .iter()
            .filter(|tr| tr.exit_reason == ExitReason::CycleTargetFlush)
            .collect();
        check(
            flush_trs.len() == 12
                && flush_trs
                    .iter()
                    .all(|tr| tr.exit_queue_wait_ms == 0 && tr.drift_e8 == 0),
            &format!(
                "{vdir}: expected 12 CycleTargetFlush trades (3 pos x 4 tiers) with 0 queue wait"
            ),
        )?;
        let regs: Vec<VaultRegimeRecord> =
            read_jsonl_values(&dir.0.join(vdir).join("regime_1m.jsonl"))?
                .into_iter()
                .map(serde_json::from_value)
                .collect::<Result<Vec<_>, _>>()?;
        check(
            !regs.is_empty()
                && regs.iter().all(|r| {
                    r.tiers.iter().all(|tr| {
                        tr.cycle_flush
                            .as_ref()
                            .is_some_and(|c| c.cycle_state == "TARGET_ARMED")
                    })
                }),
            &format!("{vdir}: regime_1m must emit TARGET_ARMED"),
        )?;
    }
    Ok(())
}

#[test]
fn test_3_edge_case_zero_open_positions_take_profit_sv_triggers_target_flush() -> TestResult {
    let dir = TempDirGuard::new("target_0pos_tp")?;
    let mut run = AblationRunner::with_tiers(0.0, 1, &[CapitalTier::tier100()]);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, 100)?;

    let mut t = 10 * SEC;
    let mut flushed = false;
    for _ in 0..45 {
        t = open_pos_causal(
            &mut run,
            t,
            "SOLUSDT",
            Side::Long,
            100 * E8,
            100_000,
            1_000 * E8,
        )?;
        t += 2 * SEC;
        let tp_px = 100 * E8 + (100 * E8 * 17) / 10_000;
        // Fill Maker TakeProfitSv directly while BookL2 stays flat so +1.0% crosses strictly on closed wallet (0 open positions).
        run.process_event(&ev_trade(
            t,
            "SOLUSDT",
            Side::Long,
            tp_px + 100_000,
            10_000 * E8,
        ))?;
        t += 2 * SEC;
        if let Some(p) = run.process_event(&ev_book(
            t,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))? {
            if p.snapshots.iter().any(|s| {
                s.arm == ArmId::M3TargetV3
                    && s.cycle_flush
                        .as_ref()
                        .is_some_and(|c| c.cycles_completed >= 1)
            }) {
                flushed = true;
                break;
            }
        }
        t += 5 * SEC;
    }
    check(
        flushed,
        "sequential TakeProfitSv wins must cross +1.0% and fire TargetMtmAll",
    )?;

    // Send subsequent BookL2 ticks -> must NOT re-trigger loop
    for k in 1..=3 {
        run.process_event(&ev_book(
            t + k * 60 * SEC,
            "SOLUSDT",
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }

    let sum: AblationSummary = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "zero drift required")?;
    let m3_snap = sum
        .portfolios
        .iter()
        .find(|p| p.arm == ArmId::M3TargetV3 && p.tier == CapitalTier::tier100())
        .ok_or("missing M3TargetV3 Tier100")?;
    let cfe = m3_snap.cycle_flush.as_ref().ok_or("missing cycle_flush")?;
    check(
        cfe.cycles_completed == 1
            && cfe.cycle_start_w_op_e8 == m3_snap.wallet_e8
            && m3_snap.wallet_e8 > CapitalTier::tier100().initial_wallet_e8()
            && cfe.vault_locked_e8 > 0,
        &format!(
            "M3TargetV3 post-flush state mismatch: cycles={} start_w={} wallet={} vl={} w0={}",
            cfe.cycles_completed,
            cfe.cycle_start_w_op_e8,
            m3_snap.wallet_e8,
            cfe.vault_locked_e8,
            CapitalTier::tier100().initial_wallet_e8(),
        ),
    )?;

    let evs = read_jsonl_values(&dir.0.join("M3_TargetV3").join("events.jsonl"))?;
    let cf_evs: Vec<_> = evs
        .iter()
        .filter(|e| e["event_type"] == "cycle_flush")
        .collect();
    check(cf_evs.len() == 1, "must emit exactly 1 CycleFlush event")?;
    let ce0 = cf_evs[0];
    let rc0 = ce0["reds_closed"].as_u64().ok_or("rc0")?;
    let tf0 = ce0["taker_fills"].as_u64().ok_or("tf0")?;
    let dr0 = ce0["drift_e8"].as_i64().ok_or("dr0")?;
    let vt0 = ce0["vault_transfer_e8"].as_i64().ok_or("vt0")?;
    let np0 = ce0["net_post_e8"].as_i64().ok_or("np0")?;
    let ow0 = ce0["op_wallet_after_e8"].as_i64().ok_or("ow0")?;
    check(
        ce0["variant"] == "TargetMtmAll"
            && rc0 == 0
            && tf0 == 0
            && dr0 == 0
            && i128::from(vt0) == i128::from(np0) / 2
            && i128::from(ow0) == m3_snap.wallet_e8,
        "0-open-position TakeProfitSv flush must have 0 reds_closed, 0 taker_fills, clean NET_50_50 sweep",
    )?;
    let trs = read_vault_trades(&dir.0, "M3_TargetV3")?;
    check(
        !trs.is_empty()
            && trs
                .iter()
                .all(|tr| tr.exit_reason == ExitReason::TakeProfitSv),
        "all closed trades must be TakeProfitSv with 0 CycleTargetFlush Taker trades",
    )?;
    Ok(())
}

#[test]
fn test_4_dir_drift_exp05_analytic_parity_and_runner_drain_only() -> TestResult {
    // Part A: Analytic vector parity & hysteresis matching mod_exp05_fsm.py
    let mut tracker = DirDriftTracker::new();
    let mut pyref = PyExp05Ref::new();
    let base = 1_000 * E8; // $1000.00000000 = 100_000_000_000 e8

    // Guard validations: OOB sym, negative bucket, non-positive mid, out-of-order
    check(
        !tracker.push_closed_minute(24, 0, base),
        "OOB sym must fail",
    )?;
    check(
        !tracker.push_closed_minute(0, -1, base),
        "neg bucket must fail",
    )?;
    check(!tracker.push_closed_minute(0, 0, 0), "zero mid must fail")?;

    // Warmup < 360 closed minutes -> ready == false
    for m in 0..360_i64 {
        check(tracker.push_closed_minute(0, m, base), "push warmup failed")?;
        let (pr, pl, ps) = pyref.step_closed(m, base);
        let d = tracker.current_decision(0);
        check(
            !d.ready && !d.block_long && !d.block_short && !pr && !pl && !ps,
            "warmup < 360m must remain unready",
        )?;
    }
    check(
        !tracker.push_closed_minute(0, 359, base),
        "out-of-order minute_bucket must be rejected",
    )?;

    // Minute 360: +599.9 bps (1_059_990_000_00 / 1_000_000_000_00 - 1) -> must NOT trigger!
    // Minute 361: +600.0 bps -> triggers block_short == true (blocks Short, permits Long)
    // Minute 362: +301.0 bps -> hysteresis HOLDS block_short == true
    // Minute 363: +300.0 bps -> hysteresis RELEASES block_short == false
    // Minute 364: -599.9 bps -> stays false
    // Minute 365: -600.0 bps -> triggers block_long == true (blocks Long, permits Short)
    // Minute 366: -301.0 bps -> hysteresis HOLDS block_long == true
    // Minute 367: -300.0 bps -> hysteresis RELEASES block_long == false
    let vectors = [
        (360_i64, 105_999_000_000_i64, false, false),
        (361, 106_000_000_000, false, true),
        (362, 103_010_000_000, false, true),
        (363, 103_000_000_000, false, false),
        (364, 94_001_000_000, false, false),
        (365, 94_000_000_000, true, false),
        (366, 96_990_000_000, true, false),
        (367, 97_000_000_000, false, false),
    ];
    for &(m, mid, exp_bl, exp_bs) in &vectors {
        check(tracker.push_closed_minute(0, m, mid), "push step failed")?;
        let (pr, py_bl, py_bs) = pyref.step_closed(m, mid);
        let d = tracker.current_decision(0);
        check(
            d.ready
                && pr
                && d.block_long == exp_bl
                && d.block_short == exp_bs
                && py_bl == exp_bl
                && py_bs == exp_bs
                && tracker.vetoes_side(0, Side::Long) == exp_bl
                && tracker.vetoes_side(0, Side::Short) == exp_bs,
            &format!("EXP_05 parity mismatch at minute {m}: got {d:?}"),
        )?;
    }

    // Zero-lookahead observe_tick check on symbol 1
    for m in 0..360_i64 {
        check(
            tracker.observe_tick(1, m * DIR_DRIFT_BUCKET_NS, base),
            "tick warmup",
        )?;
    }
    check(
        !tracker.observe_tick(1, -1, base)
            && !tracker.observe_tick(1, 359 * DIR_DRIFT_BUCKET_NS - 1, 0),
        "invalid live tick must fail",
    )?;
    // Current bucket 360 jumps +700 bps in-progress -> MUST NOT commit until bucket 361 arrives!
    check(
        tracker.observe_tick(1, 360 * DIR_DRIFT_BUCKET_NS, 107_000_000_000),
        "in-progress minute observe_tick",
    )?;
    let d_inprog = tracker.current_decision(1);
    check(
        !d_inprog.block_short,
        "zero-lookahead: in-progress minute 360 must NOT affect decision before close",
    )?;
    check(
        tracker.observe_tick(1, 361 * DIR_DRIFT_BUCKET_NS, 107_000_000_000),
        "minute 361 closes minute 360",
    )?;
    check(
        tracker.current_decision(1).block_short,
        "closing minute 360 (+700 bps) must trigger block_short",
    )?;

    // Part B: End-to-end AblationRunner drain-only + veto + Tier100 dedup test
    let dir = TempDirGuard::new("exp05_runner_drain")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults(&dir.0)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // Open a Short on ADAUSDT (in all 3 universes) calmly BEFORE EXP_05 triggers.
    let t_open = open_pos_causal(
        &mut run,
        10 * SEC,
        "ADAUSDT",
        Side::Short,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    let start_min = t_open / MIN + 1;

    // Stream 361 closed 1-minute steps ramping SOLUSDT +650 bps (+1.8 bps/min -> tiny sigma_60s <= 5 bps!)
    // so EXP_05 triggers block_short cleanly on SOLUSDT without tripping StormShield or VolCap,
    // and keep ADAUSDT Short underwater slightly (-10 bps) without touching TP/SL so ADAUSDT stays OPEN.
    let mut last_ts = start_min * MIN;
    run.process_event(&ev_book(
        last_ts,
        "ADAUSDT",
        100_090_000 * 100,
        100_100_000 * 100,
        1_000 * E8,
        1_000 * E8,
    ))?;
    for m in 0..=361_i64 {
        last_ts = (start_min + m) * MIN;
        let sol_bid = 100 * E8 + (m * 1_800_000); // +1.8 bps/min -> +650 bps by m=361
        run.process_event(&ev_book(
            last_ts,
            "SOLUSDT",
            sol_bid,
            sol_bid + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_obbo(last_ts, "SOLUSDT", sol_bid, sol_bid + 100_000))?;
        // Keep ADAUSDT calm and alive
        run.process_event(&ev_book(
            last_ts + 5 * MS,
            "ADAUSDT",
            100_090_000 * 100,
            100_100_000 * 100,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }

    // Seed calm micro volatility inside last 60s on SOLUSDT (~14 bps << 120 bps VolCap/StormShield),
    // then attempt 2 contra-trend SHORT entries separated by 10s (<60s dedup -> 1 ShieldVetoSignal on Tier100),
    // PLUS 1 pro-trend LONG entry (which MUST be allowed, NOT vetoed by DirDrift).
    let sol_now = 100 * E8 + (361 * 1_800_000);
    let jump = sol_now / 500;
    let bump = sol_now / 250;
    for k in 0..2_i64 {
        let ts = last_ts + k * 12 * SEC;
        run.process_event(&ev_obbo(ts + SEC, "SOLUSDT", sol_now, sol_now + 100_000))?;
        run.process_event(&ev_book(
            ts + SEC,
            "SOLUSDT",
            sol_now,
            sol_now + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_book(
            ts + 2 * SEC,
            "SOLUSDT",
            sol_now + jump,
            sol_now + jump + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_book(
            ts + 3 * SEC,
            "SOLUSDT",
            sol_now,
            sol_now + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_obbo(
            ts + 3 * SEC,
            "SOLUSDT",
            sol_now,
            sol_now + 100_000,
        ))?;
        run.process_event(&ev_obbo(
            ts + 5 * SEC,
            "SOLUSDT",
            sol_now - bump,
            sol_now - bump + 100_000,
        ))?;
        run.process_event(&ev_otrade(
            ts + 5 * SEC + 5 * MS,
            "SOLUSDT",
            Side::Short,
            sol_now - bump,
            500 * E8,
        ))?;
        run.process_event(&ev_book(
            ts + 5 * SEC + 10 * MS,
            "SOLUSDT",
            sol_now,
            sol_now + 100_000,
            E8,
            5_000 * E8,
        ))?;
        run.process_event(&ev_obbo(
            ts + 6 * SEC,
            "SOLUSDT",
            sol_now,
            sol_now + 100_000,
        ))?;
        run.process_event(&ev_book(
            ts + 6 * SEC,
            "SOLUSDT",
            sol_now,
            sol_now + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
    }
    let t_long = last_ts + 30 * SEC;
    run.process_event(&ev_obbo(
        t_long,
        "SOLUSDT",
        sol_now + bump,
        sol_now + bump + 100_000,
    ))?;
    run.process_event(&ev_otrade(
        t_long + 5 * MS,
        "SOLUSDT",
        Side::Long,
        sol_now + bump,
        500 * E8,
    ))?;
    run.process_event(&ev_book(
        t_long + 10 * MS,
        "SOLUSDT",
        sol_now,
        sol_now + 100_000,
        5_000 * E8,
        E8,
    ))?;

    let pre_pulse_t = ((t_long / (60 * SEC)) + 2) * (60 * SEC);
    let pre_fin = run
        .process_event(&ev_book(
            pre_pulse_t,
            ORACLE_SYMBOL,
            50_000 * E8,
            50_001 * E8,
            1_000 * E8,
            1_000 * E8,
        ))?
        .ok_or("expected pulse")?;
    for snap in &pre_fin.snapshots {
        if matches!(
            snap.arm,
            ArmId::M4TargetV3 | ArmId::M4TargetV4 | ArmId::M4Manual
        ) {
            check(
                snap.active_slots >= 1 && snap.veto_breakdown.dir_drift >= 2,
                &format!(
                    "{:?}@{:?}: drain-only failed or contra-trend Short not vetoed (slots={}, dir_drift={})",
                    snap.arm, snap.tier, snap.active_slots, snap.veto_breakdown.dir_drift
                ),
            )?;
        } else {
            check(
                snap.veto_breakdown.dir_drift == 0,
                &format!(
                    "{:?}: EXP_05 must have ZERO effect on non-M4 EXP_05 arms",
                    snap.arm
                ),
            )?;
        }
    }

    let sum: AblationSummary = run.finish(0)?;
    check(
        sum.global_max_abs_drift_e8 == 0,
        "EXP_05 E2E drift must be 0",
    )?;
    for arm in [ArmId::M4TargetV3, ArmId::M4TargetV4, ArmId::M4Manual] {
        let vdir = policy_for(arm).vault_dir_name();
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let dd_sigs: Vec<_> = evs
            .iter()
            .filter(|e| e["event_type"] == "shield_veto_signal" && e["layer"] == "dir_drift")
            .collect();
        check(
            dd_sigs.len() == 1
                && dd_sigs[0]["tier"] == "Tier100"
                && dd_sigs[0]["dir_drift_6h_bps"].as_f64().unwrap_or(0.0) >= 600.0,
            &format!("{vdir}: expected exactly 1 deduplicated Tier100 DirDrift ShieldVetoSignal"),
        )?;
        // Verify EOF trade for ADAUSDT was NOT force-closed by EXP_05 when SOLUSDT triggered
        let trs = read_vault_trades(&dir.0, vdir)?;
        check(
            trs.iter()
                .any(|tr| tr.symbol == "ADAUSDT" && tr.exit_reason == ExitReason::EndOfStreamMtm),
            &format!("{vdir}: pre-existing ADAUSDT Short must remain open until EndOfStream"),
        )?;
    }
    Ok(())
}

#[test]
fn test_5_bg01_16_arms_tier100_and_strict_size_of_invariants() -> TestResult {
    check(
        size_of::<DirDriftSample>() == 16
            && size_of::<DirDriftDecision>() == 16
            && size_of::<DirDriftSymbolState>() == 5_824
            && size_of::<[DirDriftSymbolState; MAX_DIR_DRIFT_SYMS]>() == 139_776
            && size_of::<DirDriftTracker>() <= 32
            && size_of::<TargetCycleState>() == 128
            && size_of::<[Bg01ArmTray; ArmId::COUNT]>() <= 327_680,
        "V4.3-I struct size invariants failed",
    )?;

    let dir = TempDirGuard::new("bg01_10arms")?;
    let mut run = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    run.enable_vaults_with_options(&dir.0, false)?; // post_close_telemetry = false!
    seed_24_specs_and_books(&mut run, 100)?;

    let t_tp = push_long_tp_win(&mut run, 10 * SEC, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    // +25s later hit +25 bps above TP reference -> BG-01 Up first hit across all 10 arms on Tier100 ONLY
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
    check(sum.global_max_abs_drift_e8 == 0, "BG-01 10-arm drift != 0")?;

    for arm in ArmId::ALL {
        let vdir = policy_for(arm).vault_dir_name();
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let bg01_evs: Vec<_> = evs
            .iter()
            .filter(|e| e["event_type"] == "post_tp_first_hit_60s")
            .collect();
        check(
            bg01_evs.len() == 1 && bg01_evs[0]["tier"] == "Tier100",
            &format!("{vdir}: expected exactly 1 BG-01 event on Tier100 ONLY under no-post-close"),
        )?;
    }
    Ok(())
}
