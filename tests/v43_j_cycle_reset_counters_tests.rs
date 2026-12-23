#![forbid(unsafe_code)]
#![deny(clippy::unwrap_used, clippy::expect_used, clippy::panic)]

use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};

use serde_json::Value;
use vortex_alfa::application::ablation_cycle_counters::{
    CycleBaselineCounters, CycleTotalsSnapshot,
};
use vortex_alfa::application::ablation_runner::AblationRunner;
use vortex_alfa::application::ablation_vault_types::VaultLatestState;
use vortex_alfa::domain::arms::policy_for;
use vortex_alfa::domain::arms::universes::{all_v43_tradeable_union, ORACLE_SYMBOL};
use vortex_alfa::domain::signals::ablation_types::{
    ArmId, ArmMetricsSnapshot, CapitalTier, LiveEvent,
};
use vortex_alfa::domain::types::{Side, SCALE_E8};

type TestResult = Result<(), Box<dyn Error>>;

const E8: i64 = SCALE_E8 as i64;
const SEC: i64 = 1_000_000_000;
const MS: i64 = 1_000_000;
const MIN: i64 = 60 * SEC;
const HOUR: i64 = 3_600 * SEC;
const HOUR_24: i64 = 24 * HOUR;

const _: () = assert!(std::mem::size_of::<CycleBaselineCounters>() <= 64);

static TEMP_SEQ: AtomicU64 = AtomicU64::new(1);

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(tag: &str) -> Result<Self, Box<dyn Error>> {
        let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
        let p = std::env::temp_dir().join(format!("v43j_{tag}_{}_{seq}", std::process::id()));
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
    Ok(((t / MIN) + 2) * MIN)
}

/// Injects 362 minutes of rising trend on `drift_sym` (+650 bps -> EXP_05 blocks Short)
/// and 122 storm minutes on `storm_sym` (sigma_60s ~ 93 bps -> A2.4 StormShield active).
fn inject_storm_and_drift(
    run: &mut AblationRunner,
    t_start: i64,
    storm_sym: &str,
    drift_sym: &str,
) -> Result<(i64, i64), Box<dyn Error>> {
    let start_min = (t_start / MIN) + 1;
    let (bq0, px0, tk) = (1_000 * E8, 100 * E8, 100_000_i64);
    let dip_48bp = (px0 * 48) / 10_000;
    let mut last_t = start_min * MIN;
    for m in 0..=361_i64 {
        let t = (start_min + m) * MIN;
        last_t = t;
        let d_px = px0 + m * 1_800_000;
        run.process_event(&ev_book(t, drift_sym, d_px, d_px + tk, bq0, bq0))?;
        run.process_event(&ev_obbo(t, drift_sym, d_px, d_px + tk))?;
        if m >= 240 {
            run.process_event(&ev_book(t + 49 * SEC, storm_sym, px0, px0 + tk, bq0, bq0))?;
            run.process_event(&ev_book(
                t + 50 * SEC,
                storm_sym,
                px0 - dip_48bp,
                px0 - dip_48bp + tk,
                bq0,
                bq0,
            ))?;
            run.process_event(&ev_book(t + 51 * SEC, storm_sym, px0, px0 + tk, bq0, bq0))?;
            run.process_event(&ev_book(
                t + 52 * SEC,
                storm_sym,
                px0 - dip_48bp,
                px0 - dip_48bp + tk,
                bq0,
                bq0,
            ))?;
            run.process_event(&ev_book(t + 53 * SEC, storm_sym, px0, px0 + tk, bq0, bq0))?;
            run.process_event(&ev_book(t + 59 * SEC, storm_sym, px0, px0 + tk, bq0, bq0))?;
        }
    }
    let final_d_px = px0 + 361 * 1_800_000;
    let t_calm = last_t + 3 * MIN;
    run.process_event(&ev_book(t_calm, storm_sym, px0, px0 + tk, bq0, bq0))?;
    run.process_event(&ev_obbo(t_calm, storm_sym, px0, px0 + tk))?;
    run.process_event(&ev_book(
        t_calm + MS,
        drift_sym,
        final_d_px,
        final_d_px + tk,
        bq0,
        bq0,
    ))?;
    run.process_event(&ev_obbo(
        t_calm + MS,
        drift_sym,
        final_d_px,
        final_d_px + tk,
    ))?;
    Ok((t_calm + 5 * SEC, final_d_px))
}

fn pulse_oracle(run: &mut AblationRunner, t: i64) -> Result<i64, Box<dyn Error>> {
    let tp = ((t / MIN) + 2) * MIN;
    run.process_event(&ev_book(
        tp,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;
    Ok(tp)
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

fn read_latest_state(vault_dir: &Path) -> Result<VaultLatestState, Box<dyn Error>> {
    Ok(serde_json::from_str(&fs::read_to_string(
        vault_dir.join("latest_state.json"),
    )?)?)
}

fn find_lm_port<'a>(lm: &'a Value, arm: &str, tier: &str) -> Result<&'a Value, Box<dyn Error>> {
    lm["portfolios"]
        .as_array()
        .ok_or("missing portfolios array in live_matrix.json")?
        .iter()
        .find(|p| p["arm"] == arm && p["tier"] == tier)
        .ok_or_else(|| format!("missing live_matrix portfolio {arm}@{tier}").into())
}

fn find_snap(
    st: &VaultLatestState,
    arm: ArmId,
    tier: CapitalTier,
) -> Result<&ArmMetricsSnapshot, Box<dyn Error>> {
    st.snapshots
        .iter()
        .find(|s| s.arm == arm && s.tier == tier)
        .ok_or_else(|| format!("missing latest_state snapshot {arm:?}@{tier}").into())
}

fn val_i128(v: &Value, key: &str) -> Result<i128, Box<dyn Error>> {
    v.get(key)
        .and_then(Value::as_i64)
        .map(i128::from)
        .ok_or_else(|| format!("missing/non-i64 key {key}").into())
}

fn val_u64(v: &Value, key: &str) -> Result<u64, Box<dyn Error>> {
    v.get(key)
        .and_then(Value::as_u64)
        .ok_or_else(|| format!("missing/non-u64 key {key}").into())
}

fn val_f64(v: &Value, key: &str) -> Result<f64, Box<dyn Error>> {
    v.get(key)
        .and_then(Value::as_f64)
        .ok_or_else(|| format!("missing/non-f64 key {key}").into())
}

fn assert_cycle_reset_zero(
    lm_p: &Value,
    snap: &ArmMetricsSnapshot,
    w0_e8: i128,
    exp_cycles: u64,
    label: &str,
) -> TestResult {
    let exp_w_base = w0_e8.max(snap.wallet_e8);
    check(
        exp_w_base > 0
            && snap.cycles_completed == exp_cycles
            && snap.active_slots == 0
            && snap.unrealized_pnl_e8 == 0
            && snap.cycle_trades_closed == 0
            && snap.cycle_win_rate_pct.abs() < 1e-9
            && snap.cycle_realized_net_e8 == 0
            && snap.cycle_realized_net_usd.abs() < 1e-9
            && snap.cycle_mtm_pct.abs() < 1e-9
            && snap.cycle_liquidations == 0
            && snap.cycle_a24_vetoes == 0
            && snap.cycle_dd_vetoes == 0
            && snap.cycle_start_w_op_e8 == exp_w_base
            && snap.max_abs_drift_e8 == 0,
        &format!("{label} latest_state cycle reset mismatch: {snap:?}"),
    )?;
    let lm_op = val_i128(lm_p, "op_wallet_e8")?;
    check(
        lm_op == snap.wallet_e8
            && val_u64(lm_p, "cycles_completed")? == exp_cycles
            && val_u64(lm_p, "active_slots")? == 0
            && val_u64(lm_p, "cycle_trades_closed")? == 0
            && val_f64(lm_p, "cycle_win_rate_pct")?.abs() < 1e-9
            && val_i128(lm_p, "cycle_realized_net_e8")? == 0
            && val_f64(lm_p, "cycle_realized_net_usd")?.abs() < 1e-9
            && val_f64(lm_p, "cycle_mtm_pct")?.abs() < 1e-9
            && val_u64(lm_p, "cycle_liquidations")? == 0
            && val_u64(lm_p, "cycle_a24_vetoes")? == 0
            && val_u64(lm_p, "cycle_dd_vetoes")? == 0
            && val_i128(lm_p, "cycle_start_w_op_e8")? == exp_w_base
            && val_i128(lm_p, "max_abs_drift_e8")? == 0,
        &format!("{label} live_matrix cycle reset mismatch: {lm_p}"),
    )
}

#[test]
fn test_manual_cycle_flush_resets_cycle_counters_preserves_totals_and_f15() -> TestResult {
    let dir = TempDirGuard::new("manual_reset")?;
    let cmd_dir = dir.0.join("cmds");
    let live_path = dir.0.join("live_matrix.json");
    let tier = CapitalTier::tier200();
    let w0 = tier.initial_wallet_e8();
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![
            policy_for(ArmId::M3Manual),
            policy_for(ArmId::M5Manual),
            policy_for(ArmId::M4Manual),
        ],
        &[tier],
    );
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // 1. Six winning trades on SOLUSDT -> F1/5 funded (win #5) and manual_win_mod5 == 1 (win #6)
    let mut t = 10 * SEC;
    for _ in 0..6 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }

    // 2. One losing trade on AVAXUSDT closed via ManualPositionClose (reimbursed by F1/5, keeping F1/5 > 0)
    t = open_pos_causal(
        &mut run,
        t,
        "AVAXUSDT",
        Side::Long,
        100 * E8,
        100_000,
        10_000_000,
    )?;
    t += 5 * SEC;
    let avax_dip = 99 * E8 + 90_000_000;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        avax_dip,
        avax_dip + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    for (idx, arm_s) in ["M3Manual", "M5Manual", "M4Manual"].iter().enumerate() {
        write_cmd_atomic(
            &cmd_dir,
            &format!("01_loss_{idx}"),
            &format!(
                r#"{{"cmd_id":"t1_loss_{idx}","op":"close_position","arm":"{arm_s}","tier":"Tier200","symbol":"AVAXUSDT","side":"Long"}}"#
            ),
        )?;
    }
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // 3. Trigger real StormShield (A2.4) on PENDLEUSDT and DirDrift (DD) on EDENUSDT (M4Manual only)
    let (t_sd, eden_px) = inject_storm_and_drift(&mut run, t, "PENDLEUSDT", "EDENUSDT")?;
    t = trigger_signal_only(&mut run, t_sd, "PENDLEUSDT", Side::Long, 100 * E8, 100_000)?;
    t += 15 * SEC;
    t = trigger_signal_only(&mut run, t, "EDENUSDT", Side::Short, eden_px, 100_000)?;
    t = pulse_oracle(&mut run, t)?;

    // Capture pre-flush baselines for all 3 manual arms
    let pre_latest = read_latest_state(&dir.0)?;
    let pre_lm = read_json_value(&live_path)?;
    let mut pre_stats = Vec::new();
    for (arm_id, arm_s) in [
        (ArmId::M3Manual, "M3Manual"),
        (ArmId::M5Manual, "M5Manual"),
        (ArmId::M4Manual, "M4Manual"),
    ] {
        let s = find_snap(&pre_latest, arm_id, tier)?;
        let lp = find_lm_port(&pre_lm, arm_s, "Tier200")?;
        check(
            s.trades_closed == 7
                && s.wins == 6
                && s.losses == 1
                && s.realized_net_e8 > 0
                && s.manual_reserve_e8 > 0
                && s.manual_win_mod5 == 1
                && s.cycle_trades_closed == 7
                && s.cycle_realized_net_e8 == s.realized_net_e8
                && val_u64(lp, "cycle_trades_closed")? == 7,
            &format!("{arm_s} pre-flush baseline invalid: {s:?}"),
        )?;
        if arm_id == ArmId::M4Manual {
            check(
                s.veto_breakdown.storm_shield >= 1
                    && s.veto_breakdown.dir_drift >= 1
                    && s.cycle_a24_vetoes >= 1
                    && s.cycle_dd_vetoes >= 1,
                &format!("M4Manual must record A2.4 and DD vetoes pre-flush: {s:?}"),
            )?;
        }
        pre_stats.push((
            arm_id,
            arm_s,
            s.trades_closed,
            s.realized_net_e8,
            s.manual_reserve_e8,
            s.manual_win_mod5,
            s.veto_breakdown.storm_shield,
            s.veto_breakdown.dir_drift,
        ));
    }

    // 4. Execute ManualCycleFlush on M3Manual, M5Manual, M4Manual
    for (idx, arm_s) in ["M3Manual", "M5Manual", "M4Manual"].iter().enumerate() {
        write_cmd_atomic(
            &cmd_dir,
            &format!("02_flush_{idx}"),
            &format!(
                r#"{{"cmd_id":"t1_flush_{idx}","op":"close_cycle","arm":"{arm_s}","tier":"Tier200"}}"#
            ),
        )?;
    }
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let post_latest = read_latest_state(&dir.0)?;
    let post_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, prev_tr, prev_net, prev_mr, prev_mod5, prev_a24, prev_dd) in &pre_stats {
        let s = find_snap(&post_latest, arm_id, tier)?;
        let lp = find_lm_port(&post_lm, arm_s, "Tier200")?;
        assert_cycle_reset_zero(lp, s, w0, 1, arm_s)?;
        let vl_snap = s.cycle_flush.as_ref().map_or(0, |c| c.vault_locked_e8);
        check(
            s.trades_closed == prev_tr
                && s.trades_closed >= 6
                && s.realized_net_e8 == prev_net
                && s.realized_net_e8 > 0
                && vl_snap > 0
                && val_i128(lp, "vault_locked_e8")? == vl_snap
                && s.manual_reserve_e8 == prev_mr
                && val_i128(lp, "manual_reserve_e8")? == prev_mr
                && s.manual_win_mod5 == prev_mod5
                && val_u64(lp, "manual_win_mod5")? == u64::from(prev_mod5)
                && s.veto_breakdown.storm_shield == prev_a24
                && s.veto_breakdown.dir_drift == prev_dd,
            &format!("{arm_s} historical totals/F1/5 corrupted by ManualCycleFlush: {s:?}"),
        )?;
    }

    // 5. Execute 1 new winning trade in Cycle #2 -> cycle_* counts ONLY Cycle #2
    t += 5 * SEC;
    t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    let _ = pulse_oracle(&mut run, t)?;
    let c2_latest = read_latest_state(&dir.0)?;
    let c2_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, prev_tr, prev_net, _, _, _, _) in &pre_stats {
        let s = find_snap(&c2_latest, arm_id, tier)?;
        let lp = find_lm_port(&c2_lm, arm_s, "Tier200")?;
        let delta_c2 = s.realized_net_e8 - prev_net;
        check(
            delta_c2 > 0
                && s.cycles_completed == 1
                && s.trades_closed == prev_tr + 1
                && s.cycle_trades_closed == 1
                && (s.cycle_win_rate_pct - 100.0).abs() < 1e-6
                && s.cycle_realized_net_e8 == delta_c2
                && s.cycle_mtm_pct > 0.0
                && s.cycle_a24_vetoes == 0
                && s.cycle_dd_vetoes == 0
                && s.max_abs_drift_e8 == 0
                && val_u64(lp, "trades_closed")? == prev_tr + 1
                && val_u64(lp, "cycle_trades_closed")? == 1
                && val_i128(lp, "cycle_realized_net_e8")? == delta_c2
                && (val_f64(lp, "cycle_win_rate_pct")? - 100.0).abs() < 1e-6,
            &format!("{arm_s} Cycle #2 delta mismatch: snap={s:?} lm={lp}"),
        )?;
    }

    // 6. Direct CycleBaselineCounters sanity check for veto/liquidation delta reset
    let mut base = CycleBaselineCounters::new();
    let t1 = CycleTotalsSnapshot {
        trades_closed: 10,
        wins: 7,
        liquidations: 2,
        a24_vetoes: 4,
        dd_vetoes: 3,
        realized_net_e8: 500_000_000,
    };
    base.on_cycle_closed(t1);
    let v_zero = base.compute_view(t1, 202 * E8 as i128, 0, w0, 202 * E8 as i128, 2.5, true);
    check(
        v_zero.cycle_trades_closed == 0
            && v_zero.cycle_win_rate_pct == 0.0
            && v_zero.cycle_realized_net_e8 == 0
            && v_zero.cycle_mtm_pct == 0.0
            && v_zero.cycle_liquidations == 0
            && v_zero.cycle_a24_vetoes == 0
            && v_zero.cycle_dd_vetoes == 0,
        &format!("CycleBaselineCounters exact zero reset failed: {v_zero:?}"),
    )?;

    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "Test 1 EOF drift != 0",
    )
}

#[test]
fn test_auto_stepper_bidirectional_sync_and_cycle2_manual_flush() -> TestResult {
    let dir = TempDirGuard::new("stepper_sync")?;
    let cmd_dir = dir.0.join("cmds");
    let live_path = dir.0.join("live_matrix.json");
    let tier = CapitalTier::tier200();
    let w0 = tier.initial_wallet_e8();
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        vec![
            policy_for(ArmId::M3Manual),
            policy_for(ArmId::M5Manual),
            policy_for(ArmId::M4Manual),
        ],
        &[tier],
    );
    run.enable_vaults(&dir.0)?;
    run.enable_manual_cmd_dir(&cmd_dir)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // 1. Arm Auto-Stepper = +10 bps (+0.10%) on all 3 manual arms
    for (idx, arm_s) in ["M3Manual", "M5Manual", "M4Manual"].iter().enumerate() {
        write_cmd_atomic(
            &cmd_dir,
            &format!("01_arm_{idx}"),
            &format!(
                r#"{{"cmd_id":"t2_arm_{idx}","op":"set_target","arm":"{arm_s}","tier":"Tier200","target_bps":10}}"#
            ),
        )?;
    }
    let mut t = 10 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // 2. Drive small +17 bps TP wins (0.15 SOL = $15 notional -> ~$0.02/win) so win #5 funds F1/5
    //    before crossing +10 bps (+$0.20) and auto-firing Cycle #1 (CycleTargetFlush).
    let mut mr_pre_c1: [i128; 3] = [0; 3];
    let mut mod5_pre_c1: [u8; 3] = [0; 3];
    let mut fired_c1 = false;
    for w in 1..=20_u32 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 15_000_000)?;
        t = pulse_oracle(&mut run, t)?;
        let st = read_latest_state(&dir.0)?;
        let c_all = [ArmId::M3Manual, ArmId::M5Manual, ArmId::M4Manual]
            .iter()
            .map(|&a| find_snap(&st, a, tier).map(|s| s.cycles_completed))
            .collect::<Result<Vec<_>, _>>()?;
        if c_all.iter().all(|&c| c == 0) && w >= 5 {
            for (i, &a) in [ArmId::M3Manual, ArmId::M5Manual, ArmId::M4Manual]
                .iter()
                .enumerate()
            {
                let s = find_snap(&st, a, tier)?;
                mr_pre_c1[i] = s.manual_reserve_e8;
                mod5_pre_c1[i] = s.manual_win_mod5;
            }
        }
        if c_all.iter().all(|&c| c == 1) {
            fired_c1 = true;
            break;
        }
    }
    check(
        fired_c1,
        "Auto-Stepper +10 bps failed to auto-fire Cycle #1",
    )?;

    let c1_latest = read_latest_state(&dir.0)?;
    let c1_lm = read_json_value(&live_path)?;
    for (i, (arm_id, arm_s)) in [
        (ArmId::M3Manual, "M3Manual"),
        (ArmId::M5Manual, "M5Manual"),
        (ArmId::M4Manual, "M4Manual"),
    ]
    .iter()
    .enumerate()
    {
        let s = find_snap(&c1_latest, *arm_id, tier)?;
        let lp = find_lm_port(&c1_lm, arm_s, "Tier200")?;
        assert_cycle_reset_zero(lp, s, w0, 1, arm_s)?;
        check(
            mr_pre_c1[i] > 0
                && s.manual_reserve_e8 == mr_pre_c1[i]
                && val_i128(lp, "manual_reserve_e8")? == mr_pre_c1[i]
                && s.manual_win_mod5 == mod5_pre_c1[i]
                && val_u64(lp, "manual_win_mod5")? == u64::from(mod5_pre_c1[i])
                && val_u64(lp, "target_bps")? == 10,
            &format!("{arm_s} Cycle #1 stepper auto-flush F1/5 preservation failed: {s:?}"),
        )?;
    }

    // 3. Cycle #2: 1 small TP win + 1 open position (AVAXUSDT at +4 bps uPnL < +10 bps target),
    //    then disable Stepper mid-cycle (SetManualTarget = 0) and assert ZERO corruption/desync.
    t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 15_000_000)?;
    t = pulse_oracle(&mut run, t)?;
    let post_c2_win = read_latest_state(&dir.0)?;
    let mut c2_closed_net: [i128; 3] = [0; 3];
    for (i, &a) in [ArmId::M3Manual, ArmId::M5Manual, ArmId::M4Manual]
        .iter()
        .enumerate()
    {
        c2_closed_net[i] = find_snap(&post_c2_win, a, tier)?.cycle_realized_net_e8;
        check(c2_closed_net[i] > 0, "Cycle #2 win must be positive")?;
    }
    t = open_pos_causal(
        &mut run,
        t,
        "AVAXUSDT",
        Side::Long,
        100 * E8,
        100_000,
        15_000_000,
    )?;
    t += 5 * SEC;
    let avax_up = 100 * E8 + 4_000_000;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        avax_up,
        avax_up + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = pulse_oracle(&mut run, t)?;

    let pre_off = read_latest_state(&dir.0)?;
    let mut pre_off_meta = Vec::new();
    for (i, (arm_id, arm_s)) in [
        (ArmId::M3Manual, "M3Manual"),
        (ArmId::M5Manual, "M5Manual"),
        (ArmId::M4Manual, "M4Manual"),
    ]
    .iter()
    .enumerate()
    {
        let s = find_snap(&pre_off, *arm_id, tier)?;
        check(
            s.cycles_completed == 1
                && s.active_slots == 1
                && s.cycle_trades_closed == 1
                && s.cycle_realized_net_e8 > 0
                && s.unrealized_pnl_e8 != 0,
            &format!("{arm_s} expected open pos + 1 Cycle #2 trade before disable: {s:?}"),
        )?;
        pre_off_meta.push((
            *arm_id,
            *arm_s,
            s.cycle_start_w_op_e8,
            s.cycle_realized_net_e8,
            c2_closed_net[i],
            s.trades_closed,
        ));
    }

    // Disable Auto-Stepper mid-cycle (SetManualTarget = 0) with open AVAXUSDT position
    for (idx, arm_s) in ["M3Manual", "M5Manual", "M4Manual"].iter().enumerate() {
        write_cmd_atomic(
            &cmd_dir,
            &format!("02_off_{idx}"),
            &format!(
                r#"{{"cmd_id":"t2_off_{idx}","op":"set_target","arm":"{arm_s}","tier":"Tier200","target_bps":0}}"#
            ),
        )?;
    }
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let post_off = read_latest_state(&dir.0)?;
    let post_off_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, exp_w_base, exp_c_net, exp_closed_net, exp_tr) in &pre_off_meta {
        let s = find_snap(&post_off, arm_id, tier)?;
        let lp = find_lm_port(&post_off_lm, arm_s, "Tier200")?;
        let cf = s.cycle_flush.as_ref().ok_or("missing manual cycle_flush")?;
        let mtm_gain = s.wallet_e8 + s.unrealized_pnl_e8 - s.cycle_start_w_op_e8;
        check(
            s.target_bps == 0
                && val_u64(lp, "target_bps")? == 0
                && s.cycles_completed == 1
                && s.active_slots == 1
                && s.trades_closed == exp_tr
                && s.cycle_trades_closed == 1
                && s.cycle_start_w_op_e8 == exp_w_base
                && s.cycle_realized_net_e8 == exp_c_net
                && cf.cycle_state == "MANUAL"
                && cf.cycle_op_gain_e8 == exp_closed_net
                && cf.cycle_op_gain_e8 != mtm_gain
                && s.max_abs_drift_e8 == 0,
            &format!("{arm_s} SetManualTarget(0) corrupted realized net or W_base: {s:?}"),
        )?;
    }

    // 4. Subsequent ManualCycleFlush from Cycle #2 -> cycles_completed == 2, zero double count
    for (idx, arm_s) in ["M3Manual", "M5Manual", "M4Manual"].iter().enumerate() {
        write_cmd_atomic(
            &cmd_dir,
            &format!("03_c2flush_{idx}"),
            &format!(
                r#"{{"cmd_id":"t2_c2flush_{idx}","op":"close_cycle","arm":"{arm_s}","tier":"Tier200"}}"#
            ),
        )?;
    }
    t += 2 * SEC;
    run.process_event(&ev_book(
        t,
        ORACLE_SYMBOL,
        50_000 * E8,
        50_001 * E8,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let c2_latest = read_latest_state(&dir.0)?;
    let c2_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, _, _, _, prev_tr) in &pre_off_meta {
        let s = find_snap(&c2_latest, arm_id, tier)?;
        let lp = find_lm_port(&c2_lm, arm_s, "Tier200")?;
        assert_cycle_reset_zero(lp, s, w0, 2, arm_s)?;
        check(
            s.trades_closed == prev_tr + 1,
            &format!("{arm_s} expected exactly 1 close for AVAXUSDT in Cycle #2"),
        )?;
    }
    for vdir in ["M3_Manual", "M5_Manual", "M4_Manual"] {
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let cyc_nums: Vec<u64> = evs
            .iter()
            .filter(|e| e["event_type"] == "cycle_flush")
            .filter_map(|e| e["cycle_num"].as_u64())
            .collect();
        check(
            cyc_nums == vec![1, 2],
            &format!("{vdir} expected exact cycle_nums [1, 2], got {cyc_nums:?}"),
        )?;
    }
    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "Test 2 EOF drift != 0",
    )
}

#[test]
fn test_target_v3_v4_and_target01_cycle_reset_and_anti_loop() -> TestResult {
    let dir = TempDirGuard::new("target_reset")?;
    let live_path = dir.0.join("live_matrix.json");
    let tiers = [CapitalTier::tier200(), CapitalTier::tier1000()];
    let target_arms = [
        (ArmId::M3TargetV3, "M3TargetV3", false, false),
        (ArmId::M3Target01, "M3Target01", false, false),
        (ArmId::M5HeavyTargetV3, "M5HeavyTargetV3", false, false),
        (ArmId::M5HeavyTarget01, "M5HeavyTarget01", false, false),
        (ArmId::M4TargetV3, "M4TargetV3", true, true),
        (ArmId::M4TargetV4, "M4TargetV4", true, true),
        (ArmId::M4Target01, "M4Target01", false, false),
    ];
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        60,
        target_arms.iter().map(|&(a, ..)| policy_for(a)).collect(),
        &tiers,
    );
    run.enable_vaults(&dir.0)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // 1. Trigger real A2.4 StormShield + EXP_05 DirDrift vetoes on M4TargetV3/M4TargetV4
    let (t_sd, eden_px) = inject_storm_and_drift(&mut run, 10 * SEC, "PENDLEUSDT", "EDENUSDT")?;
    let mut t = trigger_signal_only(&mut run, t_sd, "PENDLEUSDT", Side::Long, 100 * E8, 100_000)?;
    t += 15 * SEC;
    t = trigger_signal_only(&mut run, t, "EDENUSDT", Side::Short, eden_px, 100_000)?;
    t = ((t / MIN) + 2) * MIN;

    // 2. Trigger IsolatedLiquidation on LINKUSDT (0.1 LINK = $10 notional -> $2 margin loss)
    //    so op_wallet < W_0 and we verify honest negative cycle_mtm_pct + cycle_liquidations == 1!
    t = open_pos_causal(
        &mut run,
        t,
        "LINKUSDT",
        Side::Long,
        100 * E8,
        100_000,
        10_000_000,
    )?;
    t += 5 * SEC;
    run.process_event(&ev_book(
        t,
        "LINKUSDT",
        78 * E8,
        78 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = pulse_oracle(&mut run, t)?;

    let liq_latest = read_latest_state(&dir.0)?;
    let liq_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, has_a24, has_dd) in &target_arms {
        for &tier in &tiers {
            let s = find_snap(&liq_latest, arm_id, tier)?;
            let lp = find_lm_port(&liq_lm, arm_s, &tier.label())?;
            check(
                s.wallet_e8 < tier.initial_wallet_e8()
                    && s.cycle_mtm_pct < 0.0
                    && val_f64(lp, "cycle_mtm_pct")? < 0.0
                    && s.liquidations_count == 1
                    && s.cycle_liquidations == 1
                    && val_u64(lp, "cycle_liquidations")? == 1
                    && s.cycles_completed == 0,
                &format!("{arm_s}@{tier}: expected honest negative cycle_mtm_pct after liquidation: {s:?}"),
            )?;
            if has_a24 && has_dd {
                check(
                    s.cycle_a24_vetoes >= 1 && s.cycle_dd_vetoes >= 1,
                    &format!("{arm_s}@{tier}: expected A2.4 and DD vetoes pre-flush: {s:?}"),
                )?;
            }
        }
    }

    // 3. Direct honest negative cycle_mtm_pct check when op_wallet_post < W_0 right after reset
    let mut b_def = CycleBaselineCounters::new();
    let tot_def = CycleTotalsSnapshot {
        trades_closed: 3,
        wins: 1,
        liquidations: 1,
        a24_vetoes: 2,
        dd_vetoes: 2,
        realized_net_e8: -5 * E8 as i128,
    };
    b_def.on_cycle_closed(tot_def);
    let w0_200 = CapitalTier::tier200().initial_wallet_e8();
    let v_def = b_def.compute_view(tot_def, 195 * E8 as i128, 0, w0_200, w0_200, -2.5, true);
    check(
        (v_def.cycle_mtm_pct - (-2.5)).abs() < 1e-9
            && v_def.cycle_trades_closed == 0
            && v_def.cycle_liquidations == 0
            && v_def.cycle_a24_vetoes == 0
            && v_def.cycle_dd_vetoes == 0,
        &format!("honest negative cycle_mtm_pct under W_0 failed: {v_def:?}"),
    )?;

    // 4. Open SOLUSDT Long full clip and jump BookL2 to +1500 bps (+4.92% of W_0 > +3.00% after -1% liq)
    //    to fire CycleTargetFlush ONCE across ALL 7 Target arms x BOTH tiers (+7/+10/+100/+300 bps)!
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
        "SOLUSDT",
        115 * E8,
        115 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    t = pulse_oracle(&mut run, t)?;

    let post_latest = read_latest_state(&dir.0)?;
    let post_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, has_a24, has_dd) in &target_arms {
        for &tier in &tiers {
            let s = find_snap(&post_latest, arm_id, tier)?;
            let lp = find_lm_port(&post_lm, arm_s, &tier.label())?;
            let lbl = format!("{arm_s}@{tier}");
            assert_cycle_reset_zero(lp, s, tier.initial_wallet_e8(), 1, &lbl)?;
            check(
                s.liquidations_count == 1
                    && s.trades_closed >= 2
                    && val_i128(lp, "vault_locked_e8")? > 0
                    && s.wallet_e8 > tier.initial_wallet_e8(),
                &format!("{lbl}: historical liq/trades/vault must survive CycleTargetFlush: {s:?}"),
            )?;
            if has_a24 && has_dd {
                check(
                    s.veto_breakdown.storm_shield >= 1 && s.veto_breakdown.dir_drift >= 1,
                    &format!("{lbl}: historical A2.4/DD vetoes must survive reset: {s:?}"),
                )?;
            }
        }
    }

    // 5. Anti-loop verification: feed 20 extra ticks with 0 open positions -> ZERO re-trigger loop!
    for k in 1..=20_i64 {
        t += 5 * SEC;
        let px = 115 * E8 + (k % 3) * 100_000;
        run.process_event(&ev_book(
            t,
            "SOLUSDT",
            px,
            px + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))?;
        run.process_event(&ev_obbo(t + MS, "SOLUSDT", px, px + 100_000))?;
    }
    let _ = pulse_oracle(&mut run, t)?;
    let loop_latest = read_latest_state(&dir.0)?;
    let loop_lm = read_json_value(&live_path)?;
    for &(arm_id, arm_s, ..) in &target_arms {
        for &tier in &tiers {
            let s = find_snap(&loop_latest, arm_id, tier)?;
            let lp = find_lm_port(&loop_lm, arm_s, &tier.label())?;
            assert_cycle_reset_zero(
                lp,
                s,
                tier.initial_wallet_e8(),
                1,
                &format!("{arm_s}@{tier} anti-loop"),
            )?;
        }
    }

    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "Test 3 EOF drift != 0",
    )
}

#[test]
fn test_cycle_v2_tracks_w_base_nonzero_resets_counters_and_ref_intact() -> TestResult {
    let dir = TempDirGuard::new("cyclev2_ref")?;
    let live_path = dir.0.join("live_matrix.json");
    let tier = CapitalTier::tier200();
    let w0 = tier.initial_wallet_e8();
    let v2_arms = [
        (ArmId::M3CycleV2, "M3CycleV2", "M3_CycleV2"),
        (ArmId::M5HeavyCycleV2, "M5HeavyCycleV2", "M5_Heavy_CycleV2"),
        (ArmId::M4FortressV3, "M4FortressV3", "M4_FortressV3"),
    ];
    let ref_arms = [
        (ArmId::M3Ref, "M3Ref"),
        (ArmId::M5HeavyRef, "M5HeavyRef"),
        (ArmId::M4Ref, "M4Ref"),
    ];
    let mut policies = Vec::with_capacity(6);
    for &(a, ..) in &v2_arms {
        policies.push(policy_for(a));
    }
    for &(a, _) in &ref_arms {
        policies.push(policy_for(a));
    }
    let mut run = AblationRunner::with_policies_and_tiers(0.0, 60, policies, &[tier]);
    run.enable_vaults(&dir.0)?;
    run.enable_live_matrix(&live_path, 1)?;
    seed_24_specs_and_books(&mut run, 100)?;

    // 1. Accumulate >= 32 TP wins on SOLUSDT so cycle_op_gain_e8 > G_min (1% of W_op = $2.00+)
    let mut t = 10 * SEC;
    for _ in 0..32 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }

    // 2. Trigger StormShield veto on PENDLEUSDT for M4FortressV3 (within the 24h lock)
    let (t_sd, _) = inject_storm_and_drift(&mut run, t, "PENDLEUSDT", "EDENUSDT")?;
    t = trigger_signal_only(&mut run, t_sd, "PENDLEUSDT", Side::Long, 100 * E8, 100_000)?;
    let _ = pulse_oracle(&mut run, t)?;

    // Confirm LOCKED_24H pre-flush has nonzero cycle_start_w_op_e8 == W_0 > 0
    let pre_latest = read_latest_state(&dir.0)?;
    for &(arm_id, arm_s, _) in &v2_arms {
        let s = find_snap(&pre_latest, arm_id, tier)?;
        let cf = s.cycle_flush.as_ref().ok_or("missing V2 cycle_flush")?;
        check(
            s.cycles_completed == 0
                && cf.cycle_state == "LOCKED_24H"
                && cf.cycle_start_w_op_e8 == w0
                && s.cycle_start_w_op_e8 == w0
                && s.cycle_trades_closed == 32
                && cf.cycle_op_gain_e8 >= cf.g_min_e8,
            &format!("{arm_s} pre-24h V2 invariant failed: {s:?}"),
        )?;
        if arm_id == ArmId::M4FortressV3 {
            check(
                s.cycle_a24_vetoes >= 1 && s.veto_breakdown.storm_shield >= 1,
                "M4FortressV3 must have A2.4 veto pre-24h flush",
            )?;
        }
    }

    // 3. Advance past 24h (LOCKED_24H -> WATCHING) with gain >= G_min -> triggers CycleFlushV2!
    t = HOUR_24 + 10 * MIN;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let _ = pulse_oracle(&mut run, t)?;

    let post_latest = read_latest_state(&dir.0)?;
    let post_lm = read_json_value(&live_path)?;

    // 4. Verify events.jsonl, live_matrix.json, and latest_state.json for ALL 3 CycleV2 arms
    for &(arm_id, arm_s, vdir) in &v2_arms {
        let s = find_snap(&post_latest, arm_id, tier)?;
        let lp = find_lm_port(&post_lm, arm_s, "Tier200")?;
        let cf = s
            .cycle_flush
            .as_ref()
            .ok_or("missing V2 cycle_flush post")?;
        let exp_w_base = w0.max(s.wallet_e8);
        assert_cycle_reset_zero(lp, s, w0, 1, arm_s)?;
        check(
            exp_w_base > w0
                && cf.cycle_start_w_op_e8 == exp_w_base
                && cf.cycle_start_w_op_e8 > 0
                && cf.vault_locked_e8 > 0
                && s.trades_closed == 32
                && s.realized_net_e8 > 0,
            &format!("{arm_s} post-CycleFlushV2 W_base/totals failed: {s:?}"),
        )?;
        if arm_id == ArmId::M4FortressV3 {
            check(
                s.veto_breakdown.storm_shield >= 1 && s.cycle_a24_vetoes == 0,
                "M4FortressV3 A2.4 historical vs cycle delta mismatch",
            )?;
        }
        let evs = read_jsonl_values(&dir.0.join(vdir).join("events.jsonl"))?;
        let cf_ev = evs
            .iter()
            .find(|e| e["event_type"] == "cycle_flush" && e["cycle_num"] == 1)
            .ok_or_else(|| format!("{vdir}: missing cycle_flush event #1"))?;
        let ev_op_after = val_i128(cf_ev, "op_wallet_after_e8")?;
        let ev_w_base = val_i128(cf_ev, "cycle_start_w_op_e8")?;
        check(
            cf_ev["variant"] == "V2"
                && ev_w_base > 0
                && ev_w_base == w0.max(ev_op_after)
                && ev_w_base == exp_w_base
                && val_i128(cf_ev, "vault_transfer_e8")? > 0
                && val_i128(cf_ev, "drift_e8")? == 0,
            &format!("{vdir}: events.jsonl CycleFlushV2 W_base invalid: {cf_ev}"),
        )?;
    }

    // 5. Verify ALL 3 Ref arms remain untouched (cycles_completed == 0, cumulative metrics intact)
    for &(arm_id, arm_s) in &ref_arms {
        let s = find_snap(&post_latest, arm_id, tier)?;
        let lp = find_lm_port(&post_lm, arm_s, "Tier200")?;
        check(
            s.cycles_completed == 0
                && s.trades_closed == 32
                && s.cycle_trades_closed == s.trades_closed
                && s.realized_net_e8 > 0
                && s.cycle_realized_net_e8 == s.realized_net_e8
                && (s.cycle_win_rate_pct - s.win_rate * 100.0).abs() < 1e-6
                && s.cycle_mtm_pct > 0.0
                && s.max_abs_drift_e8 == 0
                && val_u64(lp, "cycles_completed")? == 0
                && val_u64(lp, "cycle_trades_closed")? == s.trades_closed
                && val_i128(lp, "cycle_realized_net_e8")? == s.realized_net_e8
                && (val_f64(lp, "cycle_mtm_pct")? - val_f64(lp, "e_mtm_pct_w0")?).abs() < 1e-6
                && val_i128(lp, "max_abs_drift_e8")? == 0,
            &format!("{arm_s} Ref arm cumulative metrics corrupted: snap={s:?} lm={lp}"),
        )?;
    }

    check(
        run.finish(0)?.global_max_abs_drift_e8 == 0,
        "Test 4 EOF drift != 0",
    )
}
