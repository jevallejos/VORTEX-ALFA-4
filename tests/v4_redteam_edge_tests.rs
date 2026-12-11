use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

use vortex_alfa::application::ablation_runner::AblationRunner;
use vortex_alfa::application::ablation_vault_types::{VaultArmSummary, VaultTradeRecord};
use vortex_alfa::domain::arms::m1_anti_loss_sv::M1_POLICY;
use vortex_alfa::domain::arms::m1_cycle_variants::{M1_V1_POLICY, M1_V2_POLICY, M1_V3_POLICY};
use vortex_alfa::domain::arms::m4_cycle_variants::{M4_V1_POLICY, M4_V2_POLICY, M4_V3_POLICY};
use vortex_alfa::domain::arms::m4_m2_steroids_18::M4_POLICY;
use vortex_alfa::domain::arms::universes::ORACLE_SYMBOL;
use vortex_alfa::domain::arms::ArmPolicy;
use vortex_alfa::domain::cycle_flush::{
    compute_cycle_settlement, g_min_e8, ratio_bps_ceil, ratio_pct_f64, ratio_within_theta_bps,
    ratio_within_theta_e6, v3_early_g_min_e8, CycleEvalAction, CycleFlushState, CycleFlushVariant,
    CyclePhase, THETA_CAP_BPS,
};
use vortex_alfa::domain::signals::ablation_types::{CapitalTier, ExitReason, LiveEvent};
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const E8_128: i128 = SCALE_E8;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;
const HOUR: i64 = 3_600 * SEC;
const HOUR_24: i64 = 24 * HOUR;
const THETA_UNIT: i128 = 600_000;

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(prefix: &str) -> Result<Self, Box<dyn Error>> {
        let nanos = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let p = std::env::temp_dir().join(format!("{prefix}_{}_{}", std::process::id(), nanos));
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

fn ev_fund(t: i64, sym: &str, rate: f64, mark_px: i64) -> LiveEvent {
    LiveEvent::FundingTick {
        recv_ns: t,
        exch_ns: t,
        symbol: sym.into(),
        funding_rate: rate,
        next_funding_ns: t + 8 * HOUR,
        mark_price_e8: mark_px,
        is_settlement: true,
    }
}

/// Submits an entry signal on `sym` (`side`) WITHOUT executing a counterparty fill trade (useful to probe cooldown vetoes without polluting 5s TFI).
fn probe_entry_signal_no_trade(
    run: &mut AblationRunner,
    t_sig: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
) -> TestResult {
    let t0 = t_sig - 5 * SEC - 20 * MS;
    let bq0 = 1_000 * E8;
    let bq1 = 5_000 * E8;
    let jump = px / 500;
    let obump = px / 250;
    let (ora_px, bids_sig, asks_sig) = match side {
        Side::Long => (px + obump, vec![[px, bq1]], vec![[px + tick, E8]]),
        Side::Short => (px - obump, vec![[px, E8]], vec![[px + tick, bq1]]),
    };
    let seq = [
        ev_obbo(t0, sym, px, px + tick),
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t_sig - 15 * MS, sym, ora_px, ora_px + tick),
        ev_otrade(t_sig - 10 * MS, sym, side, ora_px, 500 * E8),
        LiveEvent::BookL2 {
            recv_ns: t_sig,
            exch_ns: t_sig,
            symbol: sym.into(),
            bids: bids_sig,
            asks: asks_sig,
        },
        ev_obbo(t_sig + 20 * MS, sym, px, px + tick),
        ev_book(t_sig + 30 * MS, sym, px, px + tick, bq0, bq0),
    ];
    for ev in &seq {
        run.process_event(ev)?;
    }
    Ok(())
}

/// Seeds volatility + positive Binance oracle and submits an entry on `sym` (`side`) at `t_sig`.
fn submit_entry_at_exact_sig(
    run: &mut AblationRunner,
    t_sig: i64,
    sym: &str,
    side: Side,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<i64, Box<dyn Error>> {
    let t0 = t_sig - 5 * SEC - 20 * MS;
    let bq0 = 1_000 * E8;
    let bq1 = 5_000 * E8;
    let jump = px / 500;
    let obump = px / 250;
    let (ora_px, fill_side, bids_sig, asks_sig, fill_px) = match side {
        Side::Long => (
            px + obump,
            Side::Short,
            vec![[px, bq1]],
            vec![[px + tick, E8]],
            px,
        ),
        Side::Short => (
            px - obump,
            Side::Long,
            vec![[px, E8]],
            vec![[px + tick, bq1]],
            px + tick,
        ),
    };
    let seq = [
        ev_obbo(t0, sym, px, px + tick),
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t_sig - 15 * MS, sym, ora_px, ora_px + tick),
        ev_otrade(t_sig - 10 * MS, sym, side, ora_px, 500 * E8),
        LiveEvent::BookL2 {
            recv_ns: t_sig,
            exch_ns: t_sig,
            symbol: sym.into(),
            bids: bids_sig,
            asks: asks_sig,
        },
        ev_trade(t_sig + 10 * MS, sym, fill_side, fill_px, bq1 + fill_qty),
        ev_obbo(t_sig + 20 * MS, sym, px, px + tick),
        ev_book(t_sig + 30 * MS, sym, px, px + tick, bq0, bq0),
    ];
    for ev in &seq {
        run.process_event(ev)?;
    }
    Ok(t_sig + 30 * MS)
}

fn push_long_tp_win(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<i64, Box<dyn Error>> {
    let mut t = submit_entry_at_exact_sig(
        run,
        t0 + 5 * SEC + 20 * MS,
        sym,
        Side::Long,
        px,
        tick,
        fill_qty,
    )?;
    t += 2 * SEC;
    let tp_px = px + (px * 17) / 10_000;
    run.process_event(&ev_book(
        t,
        sym,
        tp_px,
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
    t += 120 * SEC;
    run.process_event(&ev_book(t, sym, px, px + tick, 1_000 * E8, 1_000 * E8))?;
    run.process_event(&ev_obbo(t, sym, px, px + tick))?;
    Ok(t + SEC)
}

fn read_arm_trades(dir: &Path, vdir: &str) -> Result<Vec<VaultTradeRecord>, Box<dyn Error>> {
    let raw = fs::read_to_string(dir.join(vdir).join("trades.jsonl"))?;
    raw.lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str(l).map_err(Into::into))
        .collect()
}

fn read_arm_events(dir: &Path, vdir: &str) -> Result<Vec<serde_json::Value>, Box<dyn Error>> {
    let raw = fs::read_to_string(dir.join(vdir).join("events.jsonl"))?;
    raw.lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| serde_json::from_str(l).map_err(Into::into))
        .collect()
}

fn read_arm_summary(dir: &Path, vdir: &str) -> Result<VaultArmSummary, Box<dyn Error>> {
    serde_json::from_str(&fs::read_to_string(dir.join(vdir).join("summary.json"))?)
        .map_err(Into::into)
}

#[test]
fn redteam_1_no_zombie_stops_cycle_arms_vs_ref_control() -> TestResult {
    let policies: Vec<&'static dyn ArmPolicy> = vec![
        &M1_POLICY,
        &M1_V1_POLICY,
        &M1_V2_POLICY,
        &M1_V3_POLICY,
        &M4_POLICY,
        &M4_V1_POLICY,
        &M4_V2_POLICY,
        &M4_V3_POLICY,
    ];
    let cycle_dirs = [
        "M1_CycleV1",
        "M1_CycleV2",
        "M1_CycleV3",
        "M4_CycleV1",
        "M4_CycleV2",
        "M4_CycleV3",
    ];
    let ref_dirs = ["M1_Ref", "M4_Ref"];

    // Branch A: Same-tick crash to dist_liq = 8.0% (-1144.5 bps -> 0.8855 * E8)
    let dir_a = TempDirGuard::new("v4_rt1a")?;
    let mut r_a = AblationRunner::with_policies_and_tiers(
        0.0,
        0,
        policies.clone(),
        &[CapitalTier::control2000()],
    );
    r_a.enable_vaults(&dir_a.0)?;
    r_a.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    r_a.process_event(&ev_spec(2, "DOGEUSDT", 10_000, 10_000_000))?;
    r_a.process_event(&ev_obbo(3, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_a.process_event(&ev_otrade(
        4,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let t = submit_entry_at_exact_sig(
        &mut r_a,
        15 * SEC + 20 * MS,
        "DOGEUSDT",
        Side::Long,
        E8,
        10_000,
        5_000 * E8,
    )?;
    let crash_8pct = 88_550_000_i64;
    r_a.process_event(&ev_book(
        t + 10 * SEC,
        "DOGEUSDT",
        crash_8pct,
        crash_8pct + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    r_a.process_event(&ev_book(
        t + 10 * SEC + 5 * MS,
        "DOGEUSDT",
        crash_8pct,
        crash_8pct + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    let sum_a = r_a.finish(0)?;
    check(sum_a.global_max_abs_drift_e8 == 0, "RT1A zero drift")?;

    for rdir in ref_dirs {
        let trs = read_arm_trades(&dir_a.0, rdir)?;
        check(
            trs.len() == 1 && trs[0].exit_reason == ExitReason::PruneEmergency,
            &format!("RT1A {rdir} must fire PruneEmergency at dist_liq=8%, got {trs:?}"),
        )?;
    }
    for cdir in cycle_dirs {
        let trs = read_arm_trades(&dir_a.0, cdir)?;
        check(
            trs.len() == 1 && trs[0].exit_reason == ExitReason::EndOfStreamMtm,
            &format!("RT1A {cdir} must emit 0 PruneEmergency at dist_liq=8%, got {trs:?}"),
        )?;
    }

    // Branch B: Chronic 24h + 700 bps (0.9300 * E8, dist_liq=12.445% > 10%, G < G_min so CycleFlush won't mask)
    let dir_b = TempDirGuard::new("v4_rt1b")?;
    let mut r_b =
        AblationRunner::with_policies_and_tiers(0.0, 0, policies, &[CapitalTier::control2000()]);
    r_b.enable_vaults(&dir_b.0)?;
    r_b.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    r_b.process_event(&ev_spec(2, "DOGEUSDT", 10_000, 10_000_000))?;
    r_b.process_event(&ev_obbo(3, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_b.process_event(&ev_otrade(
        4,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let mut tb = 10 * SEC;
    for _ in 0..22 {
        tb = push_long_tp_win(&mut r_b, tb, "DOGEUSDT", E8, 10_000, 5_000 * E8)?;
    }
    tb = submit_entry_at_exact_sig(
        &mut r_b,
        tb + 5 * SEC + 20 * MS,
        "DOGEUSDT",
        Side::Long,
        E8,
        10_000,
        150 * E8,
    )?;
    let chronic_px = 93_000_000_i64;
    let t_chr = tb + 24 * HOUR + 10 * SEC;
    r_b.process_event(&ev_book(
        t_chr,
        "DOGEUSDT",
        chronic_px,
        chronic_px + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    r_b.process_event(&ev_book(
        t_chr + 5 * MS,
        "DOGEUSDT",
        chronic_px,
        chronic_px + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    let sum_b = r_b.finish(0)?;
    check(sum_b.global_max_abs_drift_e8 == 0, "RT1B zero drift")?;

    for rdir in ref_dirs {
        let evs = read_arm_events(&dir_b.0, rdir)?;
        let chr_n = evs
            .iter()
            .filter(|e| e["action"] == "chronic_taker_close")
            .count();
        check(
            chr_n == 1,
            &format!("RT1B {rdir} must emit 1 chronic_taker_close, got {chr_n}"),
        )?;
    }
    for cdir in cycle_dirs {
        let trs = read_arm_trades(&dir_b.0, cdir)?;
        check(
            !trs.iter()
                .any(|x| x.exit_reason == ExitReason::PruneEmergency),
            &format!("RT1B {cdir} must emit 0 PruneEmergency on 24h + 700bps"),
        )?;
    }

    Ok(())
}

#[test]
fn redteam_2_real_5x_liq_and_isolated_bidirectional_30m_cooldown() -> TestResult {
    let dir = TempDirGuard::new("v4_rt2")?;
    let tiers = [CapitalTier::from_usd(500), CapitalTier::control2000()];
    let cycle_policies: Vec<&'static dyn ArmPolicy> = vec![
        &M1_V1_POLICY,
        &M1_V2_POLICY,
        &M1_V3_POLICY,
        &M4_V1_POLICY,
        &M4_V2_POLICY,
        &M4_V3_POLICY,
    ];
    let mut run = AblationRunner::with_policies_and_tiers(0.0, 0, cycle_policies, &tiers);
    run.enable_vaults(&dir.0)?;
    run.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    run.process_event(&ev_spec(2, "DOGEUSDT", 10_000, 10_000_000))?;
    run.process_event(&ev_spec(3, "UNIUSDT", 100_000, 10_000_000))?;
    run.process_event(&ev_obbo(4, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_otrade(
        5,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    // Tier500 clip ~$164 -> 100% fill; Control2000 clip ~$656 -> 66 DOGE = ~10% stub (<15%)
    let mut t = submit_entry_at_exact_sig(
        &mut run,
        15 * SEC + 20 * MS,
        "DOGEUSDT",
        Side::Long,
        E8,
        10_000,
        66 * E8,
    )?;
    // L0 PruneAntiStub closes ONLY Control2000 stub at +31m; Tier500 stays open!
    t += 31 * MIN;
    run.process_event(&ev_book(
        t,
        "DOGEUSDT",
        E8,
        E8 + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    t += 65 * SEC;
    run.process_event(&ev_book(
        t,
        "DOGEUSDT",
        E8,
        E8 + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;

    // Crash DOGEUSDT past -1944.5 bps (dist_liq <= 0%: bid=80_540_000, ask=80_550_000 -> mid=-1945.5 bps) -> IsolatedLiquidation on Tier500 ONLY
    let t_liq = t + 10 * SEC;
    let liq_px = 80_540_000_i64;
    run.process_event(&ev_obbo(t_liq, "DOGEUSDT", liq_px, liq_px + 10_000))?;
    run.process_event(&ev_book(
        t_liq,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;

    // (a) Different tier of SAME arm (Control2000 DOGEUSDT) enters & completes TP cleanly at t_liq + 20s
    let _ = push_long_tp_win(
        &mut run,
        t_liq + 20 * SEC,
        "DOGEUSDT",
        liq_px,
        10_000,
        5_000 * E8,
    )?;
    // (b) Different symbol of SAME tier (Tier500 UNIUSDT) enters & completes TP cleanly at t_liq + 200s
    let _ = push_long_tp_win(
        &mut run,
        t_liq + 200 * SEC,
        "UNIUSDT",
        10 * E8,
        100_000,
        5_000 * E8,
    )?;

    // (c) Bidirectional block: Short at t_liq + 29m40s (1780s) & Long at exact t_liq + 29m59s (1799s) BOTH vetoed on (arm, Tier500, DOGEUSDT)
    probe_entry_signal_no_trade(
        &mut run,
        t_liq + 1_780 * SEC,
        "DOGEUSDT",
        Side::Short,
        liq_px,
        10_000,
    )?;
    let t_sig_29m59 = t_liq + 1_799 * SEC;
    let t_prep = t_sig_29m59 - 5 * SEC;
    let jump_u = liq_px / 500;
    let obump = liq_px / 250;
    run.process_event(&ev_obbo(t_prep, "DOGEUSDT", liq_px, liq_px + 10_000))?;
    run.process_event(&ev_book(
        t_prep,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
        100 * E8,
        100 * E8,
    ))?;
    run.process_event(&ev_book(
        t_prep + SEC,
        "DOGEUSDT",
        liq_px + jump_u,
        liq_px + jump_u + 10_000,
        100 * E8,
        100 * E8,
    ))?;
    run.process_event(&ev_book(
        t_prep + 2 * SEC,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
        100 * E8,
        100 * E8,
    ))?;
    run.process_event(&ev_obbo(
        t_prep + 2 * SEC,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
    ))?;
    // Clear previous OFI delta with identical flat baseline inside [t_sig_29m59 - 2s, t_sig_29m59]
    run.process_event(&ev_book(
        t_sig_29m59 - 100 * MS,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
        100 * E8,
        100 * E8,
    ))?;
    run.process_event(&ev_obbo(
        t_sig_29m59 - 15 * MS,
        "DOGEUSDT",
        liq_px + obump,
        liq_px + obump + 10_000,
    ))?;
    run.process_event(&ev_otrade(
        t_sig_29m59 - 10 * MS,
        "DOGEUSDT",
        Side::Long,
        liq_px + obump,
        500 * E8,
    ))?;
    // Long signal at exact 29m59s (1799s): positive OFI (+199) -> valid signal -> blocked by cooldown!
    run.process_event(&ev_book(
        t_sig_29m59,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
        200 * E8,
        E8,
    ))?;

    // (d) Exact unlock at t_liq + 30m00s (1800s): add +4800 positive OFI without negative reversion -> ofi_l1=+1.0, unlocks right at 1800s!
    let t_unlock = t_liq + 1_800 * SEC;
    run.process_event(&ev_book(
        t_unlock,
        "DOGEUSDT",
        liq_px,
        liq_px + 10_000,
        5_000 * E8,
        E8,
    ))?;
    run.process_event(&ev_trade(
        t_unlock + 10 * MS,
        "DOGEUSDT",
        Side::Short,
        liq_px,
        10_000 * E8,
    ))?;
    let tp_unlock = liq_px + (liq_px * 17) / 10_000;
    run.process_event(&ev_book(
        t_unlock + 2 * SEC,
        "DOGEUSDT",
        tp_unlock,
        tp_unlock + 10_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_trade(
        t_unlock + 2 * SEC + 10 * MS,
        "DOGEUSDT",
        Side::Long,
        tp_unlock + 10_000,
        10_000 * E8,
    ))?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "RT2 zero drift")?;

    for cdir in [
        "M1_CycleV1",
        "M1_CycleV2",
        "M1_CycleV3",
        "M4_CycleV1",
        "M4_CycleV2",
        "M4_CycleV3",
    ] {
        let trs = read_arm_trades(&dir.0, cdir)?;
        let asum = read_arm_summary(&dir.0, cdir)?;
        let t500_doge: Vec<_> = trs
            .iter()
            .filter(|x| x.tier == CapitalTier::from_usd(500) && x.symbol == "DOGEUSDT")
            .collect();
        let t500_uni: Vec<_> = trs
            .iter()
            .filter(|x| x.tier == CapitalTier::from_usd(500) && x.symbol == "UNIUSDT")
            .collect();
        let c2k_doge_tp = trs.iter().any(|x| {
            x.tier == CapitalTier::control2000()
                && x.symbol == "DOGEUSDT"
                && x.exit_reason == ExitReason::TakeProfitSv
                && x.first_fill_ts_ns > t_liq
                && x.first_fill_ts_ns < t_liq + 60 * SEC
        });
        check(
            t500_doge.len() == 2
                && t500_doge[0].exit_reason == ExitReason::IsolatedLiquidation
                && t500_doge[1].exit_reason == ExitReason::TakeProfitSv
                && t500_doge[1].signal_ts_ns == t_unlock
                && asum.tiers[0].veto_breakdown.slot_cap >= 2
                && t500_uni.len() == 1
                && t500_uni[0].exit_reason == ExitReason::TakeProfitSv
                && c2k_doge_tp,
            &format!(
                "RT2 {cdir}: Tier500 liq+30m cooldown isolation failed: t500_doge={t500_doge:?} uni={t500_uni:?}"
            ),
        )?;
    }
    Ok(())
}

#[test]
fn redteam_3_preserved_l0_antistub_and_l1_breakeven_decay_on_cycle_arms() -> TestResult {
    // Part A: L0 AntiStub on M1_CycleV3 & M4_CycleV2 (10% fill < 15%, age > 30m -> PruneAntiStub)
    let dir_a = TempDirGuard::new("v4_rt3a")?;
    let mut r_a = AblationRunner::with_policies_and_tiers(
        0.0,
        0,
        vec![&M1_V3_POLICY, &M4_V2_POLICY],
        &[CapitalTier::control2000()],
    );
    r_a.enable_vaults(&dir_a.0)?;
    r_a.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    r_a.process_event(&ev_spec(2, "DOGEUSDT", 10_000, 10_000_000))?;
    r_a.process_event(&ev_obbo(3, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_a.process_event(&ev_otrade(
        4,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let mut t = submit_entry_at_exact_sig(
        &mut r_a,
        15 * SEC + 20 * MS,
        "DOGEUSDT",
        Side::Long,
        E8,
        10_000,
        66 * E8, // ~10% of $656 clip -> stub
    )?;
    t += 31 * MIN;
    r_a.process_event(&ev_book(
        t,
        "DOGEUSDT",
        99_980_000,
        99_990_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += 65 * SEC;
    r_a.process_event(&ev_book(
        t,
        "DOGEUSDT",
        99_980_000,
        99_990_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t += 10 * MS;
    r_a.process_event(&ev_book(
        t,
        "DOGEUSDT",
        99_980_000,
        99_990_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let sum_a = r_a.finish(0)?;
    check(sum_a.global_max_abs_drift_e8 == 0, "RT3A zero drift")?;

    for cdir in ["M1_CycleV3", "M4_CycleV2"] {
        let trs = read_arm_trades(&dir_a.0, cdir)?;
        let evs = read_arm_events(&dir_a.0, cdir)?;
        check(
            trs.len() == 1
                && trs[0].exit_reason == ExitReason::PruneAntiStub
                && trs[0].prune_rule == "AntiStub"
                && evs.iter().any(|e| e["action"] == "maker_bbo_evict")
                && evs.iter().any(|e| e["action"] == "taker_fallback_close"),
            &format!("RT3A {cdir}: L0 PruneAntiStub failed: {trs:?}"),
        )?;
    }

    // Part B: L1 Breakeven-Decay (> 8h, MAE > 120 bps -> passive +4 bps + funding, NEVER closes red at 24h via L1)
    let dir_b = TempDirGuard::new("v4_rt3b")?;
    let mut r_b = AblationRunner::with_policies_and_tiers(
        0.0,
        0,
        vec![&M1_V3_POLICY, &M4_V2_POLICY],
        &[CapitalTier::control2000()],
    );
    r_b.enable_vaults(&dir_b.0)?;
    r_b.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    r_b.process_event(&ev_spec(2, "DOGEUSDT", 100_000, 10_000_000))?;
    r_b.process_event(&ev_obbo(3, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_b.process_event(&ev_otrade(
        4,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let mut tb = submit_entry_at_exact_sig(
        &mut r_b,
        15 * SEC + 20 * MS,
        "DOGEUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    // Pay +2.0 bps funding cost
    tb += SEC;
    r_b.process_event(&ev_fund(tb, "DOGEUSDT", 0.0002, 100 * E8))?;
    // Push MAE to -150 bps (> 120 bps threshold)
    tb += SEC;
    r_b.process_event(&ev_book(
        tb,
        "DOGEUSDT",
        98 * E8 + 50_000_000,
        98 * E8 + 50_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Advance 8h05m with price STILL red (99.80 -> L1 moves TP to +4 bps + 2 bps = 100.06, never closes red!)
    tb += 8 * HOUR + 5 * MIN;
    r_b.process_event(&ev_book(
        tb,
        "DOGEUSDT",
        99 * E8 + 80_000_000,
        99 * E8 + 80_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Advance another 1h still below breakeven TP (100.03 < 100.06 -> stays open, NEVER forced red close!)
    tb += HOUR;
    r_b.process_event(&ev_book(
        tb,
        "DOGEUSDT",
        100 * E8 + 3_000_000,
        100 * E8 + 3_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Bounce to 100.08 -> passive Maker fill right at breakeven+4bps+funding (100.06)!
    tb += 10 * SEC;
    r_b.process_event(&ev_book(
        tb,
        "DOGEUSDT",
        100 * E8 + 7_000_000,
        100 * E8 + 7_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    r_b.process_event(&ev_trade(
        tb + 10 * MS,
        "DOGEUSDT",
        Side::Long,
        100 * E8 + 8_000_000,
        10_000 * E8,
    ))?;
    let sum_b = r_b.finish(0)?;
    check(sum_b.global_max_abs_drift_e8 == 0, "RT3B zero drift")?;

    for cdir in ["M1_CycleV3", "M4_CycleV2"] {
        let trs = read_arm_trades(&dir_b.0, cdir)?;
        let evs = read_arm_events(&dir_b.0, cdir)?;
        check(
            trs.len() == 1
                && trs[0].exit_reason == ExitReason::TakeProfitSv
                && trs[0].prune_rule == "BreakevenDecay"
                && trs[0].exit_px_e8 >= 100 * E8 + 6_000_000
                && trs[0].net_e8 >= -100_000
                && evs.iter().any(|e| e["rule"] == "BreakevenDecay"),
            &format!("RT3B {cdir}: L1 BreakevenDecay failed: {trs:?}"),
        )?;
    }

    Ok(())
}

#[test]
fn redteam_4_v3_cycleflex_ratchet_fsm_and_maker_first_fallback() -> TestResult {
    let w_op = 2_000 * E8_128; // G_min = $30, G_early = $200
    let t0 = 1_000 * SEC;

    // 4a: Early surplus (< 24h): blocked at 9.9% W_op or r=8.1%; arms at >=10% W_op & r<=8%
    let mut fsm = CycleFlushState::new(CycleFlushVariant::V3);
    check(
        fsm.evaluate(t0, w_op, 0, 0, 0) == CycleEvalAction::None,
        "init",
    )?;
    check(
        fsm.evaluate(t0 + HOUR, w_op, 198 * E8_128, 0, 0) == CycleEvalAction::None
            && !fsm.entry_freeze,
        "9.9% W_op (< 10%) must stay Locked24h before 24h",
    )?;
    check(
        fsm.evaluate(t0 + 2 * HOUR, w_op, 200 * E8_128, 1, 1_620_000_001) == CycleEvalAction::None
            && !fsm.entry_freeze, // 16.20000001 / 200 = 8.1% (801 bps ceil > 800 bps)
        "r > 8.0% must stay Locked24h before 24h",
    )?;
    check(
        fsm.evaluate(t0 + 3 * HOUR, w_op, 200 * E8_128, 1, 12 * E8_128)
            == CycleEvalAction::EnterArmed
            && fsm.phase == CyclePhase::Armed
            && fsm.entry_freeze,
        "10% W_op & r=6% (600 <= 800) must EnterArmed with entry_freeze=true before 24h",
    )?;

    // 4b: Defensive disarm ARMED -> WATCHING (entry_freeze=false) on G < G_min OR r > theta_v3 + 500 bps
    check(
        fsm.evaluate(t0 + 3 * HOUR + MIN, w_op, 200 * E8_128, 1, 2_602_000_000)
            == CycleEvalAction::DisarmToWatch // 26.02 / 200 = 1301 bps > 800 + 500
            && !fsm.entry_freeze
            && fsm.phase == CyclePhase::Locked24h,
        "early spike r > 800 + 500 bps must disarm & unfreeze",
    )?;

    // Post-24h disarm on G < G_min
    let mut post_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    post_fsm.evaluate(t0, w_op, 40 * E8_128, 1, 240_000_000);
    check(
        post_fsm.evaluate(t0 + HOUR_24 + SEC, w_op, 40 * E8_128, 1, 240_000_000)
            == CycleEvalAction::EnterArmed
            && post_fsm.entry_freeze,
        "post-24h arm at r=600 bps",
    )?;
    check(
        post_fsm.evaluate(t0 + HOUR_24 + 5 * SEC, w_op, 29 * E8_128, 1, 240_000_000)
            == CycleEvalAction::DisarmToWatch
            && !post_fsm.entry_freeze
            && post_fsm.phase == CyclePhase::Watching,
        "G < G_min ($29 < $30) must DisarmToWatch & release entry_freeze",
    )?;
    // Post-24h disarm boundary on r > theta + 500:
    // At 1500 bps (== theta + 500) it does NOT disarm (fires execution cleanly); at 1501 bps (> theta + 500) it DOES DisarmToWatch!
    check(
        post_fsm.evaluate(t0 + HOUR_24 + 10 * SEC, w_op, 40 * E8_128, 1, 240_000_000)
            == CycleEvalAction::EnterArmed,
        "re-arm at 600 bps",
    )?;
    check(
        post_fsm.evaluate(t0 + HOUR_24 + 15 * SEC, w_op, 40 * E8_128, 1, 6 * E8_128)
            != CycleEvalAction::DisarmToWatch, // 6 / 40 = 1500 bps == theta + 500 -> does NOT disarm!
        "exact theta+500 bps (1500) must NOT disarm",
    )?;
    let mut disarm_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    disarm_fsm.evaluate(t0, w_op, 40 * E8_128, 1, 240_000_000);
    check(
        disarm_fsm.evaluate(t0 + HOUR_24 + 10 * SEC, w_op, 40 * E8_128, 1, 240_000_000)
            == CycleEvalAction::EnterArmed,
        "arm disarm_fsm at 600 bps",
    )?;
    check(
        disarm_fsm.evaluate(t0 + HOUR_24 + 20 * SEC, w_op, 40 * E8_128, 1, 600_400_001)
            == CycleEvalAction::DisarmToWatch // 1501 bps > 1500 -> disarms before rebound!
            && !disarm_fsm.entry_freeze
            && disarm_fsm.phase == CyclePhase::Watching,
        "1501 bps > theta+500 must disarm",
    )?;

    // 4c: Ratchet rebound: does NOT fire at r_min + 149, FIRES at r_min + 150 (or theta_v3)
    let mut r_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    r_fsm.evaluate(t0, w_op, 100 * E8_128, 1, 6 * E8_128);
    let ta = t0 + HOUR_24 + SEC;
    check(
        r_fsm.evaluate(ta, w_op, 100 * E8_128, 1, 6 * E8_128) == CycleEvalAction::EnterArmed,
        "arm at 600 bps",
    )?;
    check(
        r_fsm.evaluate(ta + 10 * SEC, w_op, 100 * E8_128, 1, 4 * E8_128) == CycleEvalAction::None
            && r_fsm.r_min_bps == Some(400),
        "improve to r_min=400 bps",
    )?;
    check(
        r_fsm.evaluate(ta + 20 * SEC, w_op, 100 * E8_128, 1, 549_000_000) == CycleEvalAction::None,
        "r_min + 149 (549 bps) must NOT trigger ratchet",
    )?;
    check(
        r_fsm.evaluate(ta + 30 * SEC, w_op, 100 * E8_128, 1, 550_000_000)
            == CycleEvalAction::StartMakerExec
            && r_fsm.phase == CyclePhase::ExecutingMaker,
        "r_min + 150 (550 bps) MUST fire StartMakerExec",
    )?;

    // Rebound clamp at theta_v3 (r_min=900, theta=1000 -> fires at 1000 < 900+150)
    let mut c_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    c_fsm.evaluate(t0, w_op, 100 * E8_128, 1, 9 * E8_128);
    c_fsm.evaluate(ta, w_op, 100 * E8_128, 1, 9 * E8_128);
    check(
        c_fsm.evaluate(ta + 10 * SEC, w_op, 100 * E8_128, 1, 999_000_000) == CycleEvalAction::None
            && c_fsm.evaluate(ta + 20 * SEC, w_op, 100 * E8_128, 1, 10 * E8_128)
                == CycleEvalAction::StartMakerExec,
        "ratchet bound must clamp cleanly to theta_v3 (1000 bps)",
    )?;

    // 4d: Clean-book fire (<= 300 bps), 30m stall timeout, and 30m hard max armed timeout
    let mut clean_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    clean_fsm.evaluate(t0, w_op, 100 * E8_128, 1, 3 * E8_128);
    check(
        clean_fsm.evaluate(ta, w_op, 100 * E8_128, 1, 3 * E8_128)
            == CycleEvalAction::StartMakerExec,
        "r=300 bps clean book must transition immediately to StartMakerExec",
    )?;

    let mut stall_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    stall_fsm.evaluate(t0, w_op, 100 * E8_128, 1, 5 * E8_128);
    stall_fsm.evaluate(ta, w_op, 100 * E8_128, 1, 5 * E8_128); // r=500
    stall_fsm.evaluate(ta + 10 * MIN, w_op, 100 * E8_128, 1, 491_000_000); // -9 bps < 10 bps improve -> no stall reset!
    check(
        stall_fsm.evaluate(ta + 30 * MIN - SEC, w_op, 100 * E8_128, 1, 491_000_000)
            == CycleEvalAction::None,
        "before 30m stall timeout stays ARMED",
    )?;
    check(
        stall_fsm.evaluate(ta + 30 * MIN, w_op, 100 * E8_128, 1, 491_000_000)
            == CycleEvalAction::StartMakerExec,
        "30m stall without >= 10 bps improvement fires StartMakerExec",
    )?;

    let mut max_fsm = CycleFlushState::new(CycleFlushVariant::V3);
    max_fsm.evaluate(t0, w_op, 100 * E8_128, 1, 6 * E8_128);
    max_fsm.evaluate(ta, w_op, 100 * E8_128, 1, 6 * E8_128);
    for m in 1..30_i64 {
        let r_step = (600 - 10 * m).max(310); // keeps improving >= 10 bps until near 310
        if m < 29 {
            check(
                max_fsm.evaluate(
                    ta + m * MIN,
                    w_op,
                    100 * E8_128,
                    1,
                    i128::from(r_step) * E8_128 / 100,
                ) == CycleEvalAction::None,
                &format!("continuous improvement at min {m} stays ARMED"),
            )?;
        }
    }
    check(
        max_fsm.evaluate(ta + 30 * MIN, w_op, 100 * E8_128, 1, 310_000_000)
            == CycleEvalAction::StartMakerExec,
        "30m max armed timeout fires StartMakerExec even with prior >=10 bps improvements",
    )?;

    // 4e + 4b E2E: entry_freeze in ARMED blocks LINK & cancels resting entries while SOL TakeProfitSv still closes & adds to G_ciclo,
    // followed by 30s Maker-First partial (2 AVAX Maker 2.0 bps) -> Taker fallback ONLY on remaining 4 AVAX (5.5 bps) at +30s!
    let dir = TempDirGuard::new("v4_rt4_e2e")?;
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        600,
        vec![&M4_V3_POLICY],
        &[CapitalTier::control2000()],
    );
    run.enable_vaults(&dir.0)?;
    for sym in ["BTCUSDT", "SOLUSDT", "AVAXUSDT", "LINKUSDT"] {
        run.process_event(&ev_spec(1, sym, 100_000, 10_000_000))?;
    }
    run.process_event(&ev_obbo(2, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_otrade(
        3,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let t_start = 10 * SEC;
    let mut t = t_start;
    for _ in 0..45 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    // Open resting green SOLUSDT position (will stay open across ARMED entry, then close via TakeProfitSv while ARMED!)
    t = submit_entry_at_exact_sig(
        &mut run,
        t + 5 * SEC + 20 * MS,
        "SOLUSDT",
        Side::Long,
        100 * E8,
        100_000,
        1_000 * E8,
    )?;
    // Open red AVAXUSDT qty = 6.0 * E8 at 100.00 -> drop to 99.60 (-40 bps, loss ~ -$2.73 / $35 = ~780 bps in [300, 1000]!)
    t = submit_entry_at_exact_sig(
        &mut run,
        t + 150 * SEC,
        "AVAXUSDT",
        Side::Long,
        100 * E8,
        100_000,
        600_000_000,
    )?;
    t += 5 * SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 60_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Place a resting entry on LINKUSDT 500ms BEFORE ARMED (< 2s stale timeout) to prove EnterArmed cancels resting entries immediately!
    let t_armed = t_start + HOUR_24 + 10 * SEC;
    probe_entry_signal_no_trade(
        &mut run,
        t_armed - 500 * MS,
        "LINKUSDT",
        Side::Long,
        15 * E8,
        100_000,
    )?;
    // Cross 24h -> M4CycleV3 transitions to ARMED (entry_freeze = true, cancels resting LINKUSDT entry!)
    let mut armed_pulse = None;
    if let Some(p) = run.process_event(&ev_book(
        t_armed,
        "AVAXUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 60_100_000,
        1_000 * E8,
        1_000 * E8,
    ))? {
        armed_pulse = Some(p);
    }
    // Confirm pulse shows ARMED, entry_freeze=true, and resting_entries == 0 (resting LINK cancelled immediately!)
    let p_arm = run
        .process_event(&ev_book(
            t_armed + 600 * SEC,
            "SOLUSDT",
            100 * E8,
            100 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?
        .or(armed_pulse)
        .ok_or("expected pulse in ARMED")?;
    let arm_tel = p_arm.snapshots[0]
        .cycle_flush
        .as_ref()
        .ok_or("missing armed tel")?;
    check(
        arm_tel.cycle_state == "ARMED"
            && arm_tel.entry_freeze
            && p_arm.snapshots[0].resting_entries == 0,
        &format!(
            "expected ARMED + entry_freeze=true + resting_entries=0, got rest={} tel={arm_tel:?}",
            p_arm.snapshots[0].resting_entries
        ),
    )?;

    // Attempt new LINKUSDT entry during entry_freeze -> MUST be vetoed!
    let t_freeze_try = t_armed + 610 * SEC;
    let _ = submit_entry_at_exact_sig(
        &mut run,
        t_freeze_try,
        "LINKUSDT",
        Side::Long,
        15 * E8,
        100_000,
        500 * E8,
    )?;

    // Existing open SOLUSDT TakeProfitSv closes normally during ARMED and boosts G_ciclo!
    let g_before_tp = arm_tel.cycle_realized_net_e8;
    let t_sol_tp = t_freeze_try + 10 * SEC;
    run.process_event(&ev_book(
        t_sol_tp,
        "SOLUSDT",
        100 * E8 + 17_000_000,
        100 * E8 + 17_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_trade(
        t_sol_tp + 5 * MS,
        "SOLUSDT",
        Side::Long,
        100 * E8 + 18_000_000,
        10_000 * E8,
    ))?;

    // Now move AVAXUSDT to 99.88 (cost ~$1.05 / $36 < 300 bps -> clean book fires StartMakerExec!)
    // Put ask qty = 0.1 AVAX (10_000_000) so Trade of 2.1 AVAX fills EXACT 2.0 AVAX via Maker!
    let t_maker_start = t_sol_tp + 5 * SEC;
    run.process_event(&ev_book(
        t_maker_start,
        "AVAXUSDT",
        99 * E8 + 88_000_000,
        99 * E8 + 88_100_000,
        1_000 * E8,
        10_000_000,
    ))?;
    // At +5s (< 30s): partial Maker fill of exact 2.0 AVAX (2.0 bps fee), leaving 4.0 AVAX unfilled!
    run.process_event(&ev_trade(
        t_maker_start + 5 * SEC,
        "AVAXUSDT",
        Side::Long,
        99 * E8 + 88_100_000,
        210_000_000, // 0.1 ahead + 2.0 our Maker fill!
    ))?;
    // Check at +29s (< 30s): NO CycleFlush event yet, Taker fallback hasn't fired
    run.process_event(&ev_book(
        t_maker_start + 29 * SEC,
        "AVAXUSDT",
        99 * E8 + 88_000_000,
        99 * E8 + 88_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let cf_pre30 = read_arm_events(&dir.0, "M4_CycleV3")?
        .iter()
        .filter(|e| e["event_type"] == "cycle_flush")
        .count();
    check(
        cf_pre30 == 0,
        "CycleFlush must NOT fallback to Taker before 30s",
    )?;

    // Advance to exact +30s (fallback submits TakerClose ONLY for 4.0 AVAX remainder) + 1 tick to execute fill & settle cycle
    run.process_event(&ev_book(
        t_maker_start + 30 * SEC,
        "AVAXUSDT",
        99 * E8 + 88_000_000,
        99 * E8 + 88_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t_maker_start + 31 * SEC,
        "AVAXUSDT",
        99 * E8 + 88_000_000,
        99 * E8 + 88_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let sum = run.finish(0)?;
    check(sum.global_max_abs_drift_e8 == 0, "RT4 E2E zero drift")?;

    let trs = read_arm_trades(&dir.0, "M4_CycleV3")?;
    let evs = read_arm_events(&dir.0, "M4_CycleV3")?;
    let cf = evs
        .iter()
        .find(|e| e["event_type"] == "cycle_flush")
        .ok_or("missing RT4 CycleFlush event")?;
    let mf = cf["maker_fills"].as_u64().ok_or("maker_fills")?;
    let tf = cf["taker_fills"].as_u64().ok_or("taker_fills")?;
    let gc = i128::from(cf["g_cycle_e8"].as_i64().ok_or("g_cycle_e8")?);
    let avax = trs
        .iter()
        .find(|x| x.symbol == "AVAXUSDT")
        .ok_or("missing AVAX")?;

    // Exact exit fee verification: 2.0 AVAX @ 99.881 (Maker 2.0 bps) + 4.0 AVAX @ 99.880 (Taker 5.5 bps)
    let exp_fee_maker =
        ((200_000_000_i128 * (99 * E8_128 + 88_100_000)) / E8_128) * 20_000 / 100_000_000;
    let exp_fee_taker =
        ((400_000_000_i128 * (99 * E8_128 + 88_000_000)) / E8_128) * 55_000 / 100_000_000;
    let link_cnt = trs.iter().filter(|x| x.symbol == "LINKUSDT").count();
    check(
        link_cnt == 0
            && gc > g_before_tp
            && mf == 1
            && tf == 1
            && avax.exit_reason == ExitReason::CycleFlushV3
            && (avax.fee_out_e8 - (exp_fee_maker + exp_fee_taker)).abs() <= 2
            && !sum.portfolios[0]
                .cycle_flush
                .as_ref()
                .ok_or("tel")?
                .entry_freeze,
        &format!(
            "RT4 E2E check failed: link={link_cnt} gc={gc} vs pre={g_before_tp} mf={mf} tf={tf} fee_out={} exp={}",
            avax.fee_out_e8,
            exp_fee_maker + exp_fee_taker
        ),
    )?;
    Ok(())
}

#[test]
fn redteam_5_pathological_guards_zero_panic_nan_overflow_drift() -> TestResult {
    // 1. Domain boundary guards: G=0, G<0, W_op=0, W_op<0, N_red=999, backward timestamps, huge i128
    check(
        g_min_e8(CycleFlushVariant::V1, 0) == i128::MAX
            && g_min_e8(CycleFlushVariant::V3, -500) == i128::MAX
            && v3_early_g_min_e8(0) == i128::MAX
            && v3_early_g_min_e8(-1) == i128::MAX,
        "W_op <= 0 must sentinel g_min cleanly without overflow",
    )?;
    check(
        ratio_bps_ceil(100, 0).is_none()
            && ratio_bps_ceil(100, -50).is_none()
            && ratio_bps_ceil(0, 100) == Some(0)
            && ratio_bps_ceil(-50, 100) == Some(0),
        "ratio_bps_ceil must handle G <= 0 and L <= 0 safely",
    )?;
    check(
        !ratio_within_theta_bps(100, 0, 1_500)
            && !ratio_within_theta_bps(100, -1, 1_500)
            && !ratio_within_theta_e6(100, 0, 1_000 * THETA_UNIT)
            && !ratio_within_theta_e6(100, -1, 1_000 * THETA_UNIT)
            && ratio_within_theta_bps(0, 1, 0),
        "ratio_within_theta must reject non-positive G",
    )?;
    let big = i128::MAX / 2;
    let big_l = i128::MAX / 4;
    let _ = ratio_bps_ceil(big_l, big);
    let _ = ratio_within_theta_bps(big_l, big, THETA_CAP_BPS);
    let _ = ratio_within_theta_e6(big_l, big, i128::from(THETA_CAP_BPS) * THETA_UNIT);
    let pct_huge = ratio_pct_f64(big, 1);
    check(
        pct_huge.is_finite() && (pct_huge - 9999.99).abs() < 1e-9,
        "ratio_pct_f64 must clamp huge ratios cleanly without Inf/NaN",
    )?;
    let big_set = compute_cycle_settlement(big, big, big, -big_l);
    check(
        big_set.vault_transfer_e8 >= 0
            && big_set.actual_red_cost_e8 == big_l
            && big_set.net_post_e8 == big - big_l
            && big_set.capital_retained_e8 == big_set.net_post_e8 - big_set.vault_transfer_e8,
        "huge i128 settlement conservation without overflow",
    )?;

    // Backward timestamps & N_red = 999 on CycleFlushState::evaluate across V1, V2, V3
    for var in [
        CycleFlushVariant::V1,
        CycleFlushVariant::V2,
        CycleFlushVariant::V3,
    ] {
        let mut st = CycleFlushState::new(var);
        let t_anchor = 50_000 * SEC;
        st.evaluate(t_anchor, 0, -100 * E8_128, 999, 50 * E8_128);
        // Feed backward timestamp (< t_anchor), then jump forward > 56h, then backward again
        for &(ts, w, g, l) in &[
            (t_anchor - 10 * HOUR, 0, -100 * E8_128, 50 * E8_128),
            (t_anchor + 24 * HOUR, 2_000 * E8_128, 0, 50 * E8_128),
            (
                t_anchor + 60 * HOUR,
                2_000 * E8_128,
                -5 * E8_128,
                999 * E8_128,
            ),
            (
                t_anchor + 10 * HOUR,
                2_000 * E8_128,
                10 * E8_128,
                999 * E8_128,
            ),
            (t_anchor + 70 * HOUR, 2_000 * E8_128, 10 * E8_128, big_l),
        ] {
            let act = st.evaluate(ts, w, g, 999, l);
            check(
                act == CycleEvalAction::None && st.limbo_ns >= 0,
                &format!(
                    "{var:?} pathological input triggered unexpected transition or negative limbo"
                ),
            )?;
            let tel = st.telemetry(ts, w, 0, g, 999, l);
            check(
                tel.cycle_elapsed_secs.is_finite()
                    && tel.cycle_elapsed_h.is_finite()
                    && tel.ratio_pct.is_finite()
                    && tel.theta_pct.is_finite()
                    && tel.limbo_secs.is_finite()
                    && tel.limbo_hours.is_finite()
                    && tel.theta_bps.is_none_or(|tb| tb <= THETA_CAP_BPS),
                &format!("{var:?} telemetry non-finite or exceeded cap: {tel:?}"),
            )?;
        }
    }

    // 2. End-to-end AblationRunner with backward timestamps & huge price swings -> 0 drift, 0 NaN/panic
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![&M1_V3_POLICY, &M4_V3_POLICY],
        &[CapitalTier::micro64()],
    );
    run.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    run.process_event(&ev_spec(2, "DOGEUSDT", 10_000, 10_000_000))?;
    run.process_event(&ev_obbo(10 * SEC, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_book(
        10 * SEC,
        "DOGEUSDT",
        E8,
        E8 + 10_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        5 * SEC,
        "DOGEUSDT",
        E8,
        E8 + 10_000,
        1_000 * E8,
        1_000 * E8,
    ))?; // backward ts!
    run.process_event(&ev_book(
        10 * SEC + 72 * HOUR,
        "DOGEUSDT",
        E8,
        E8 + 10_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let sum = run.finish(0)?;
    check(
        sum.global_max_abs_drift_e8 == 0
            && sum
                .portfolios
                .iter()
                .all(|p| p.max_abs_drift_e8 == 0 && p.win_rate.is_finite()),
        "RT5 pathological runner drift/finite check failed",
    )?;

    Ok(())
}
