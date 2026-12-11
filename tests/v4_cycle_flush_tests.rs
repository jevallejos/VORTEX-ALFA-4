use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use vortex_alfa::application::ablation_ledger::PortfolioLedger;
use vortex_alfa::application::ablation_runner::{AblationRunner, AblationSummary};
use vortex_alfa::application::ablation_vault_types::{
    VaultArmSummary, VaultLatestState, VaultRegimeRecord, VaultSummaryAll, VaultTradeRecord,
};
use vortex_alfa::domain::arms::m1_cycle_variants::M1_V1_POLICY;
use vortex_alfa::domain::arms::m4_cycle_variants::{M4_V1_POLICY, M4_V2_POLICY, M4_V3_POLICY};
use vortex_alfa::domain::arms::policy_for;
use vortex_alfa::domain::arms::universes::{
    all_v13_tradeable_union, EXTRA_6, HIVOL_12, ORACLE_SYMBOL, STANDARD_12, UNIVERSE_18,
};
use vortex_alfa::domain::cycle_flush::{
    compute_cycle_settlement, ratio_bps_ceil, ratio_within_theta_bps, ratio_within_theta_e6,
    theta_v1_bps, theta_v2_bps, CycleEvalAction, CycleFlushState, CycleFlushVariant, CyclePhase,
};
use vortex_alfa::domain::signals::ablation_types::{ArmId, CapitalTier, ExitReason, LiveEvent};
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

/// Independent closed-form V1 schedule: locked `< 24h`, `1500` in `[24h, 36h)`, `+100 bps/h` capped at `3500` (`56h`).
fn closed_form_v1_bps(elapsed_ns: i64) -> Option<i64> {
    if elapsed_ns < 24 * 3_600 * 1_000_000_000 {
        return None;
    }
    let h = elapsed_ns / (3_600 * 1_000_000_000);
    if h < 36 {
        Some(1_500)
    } else {
        Some((1_500 + (h - 36) * 100).min(3_500))
    }
}

/// Independent closed-form V2 schedule: locked `< 24h`, `1000 + 100 * floor(h - 24)` capped at `3500` (`49h`).
fn closed_form_v2_bps(elapsed_ns: i64) -> Option<i64> {
    if elapsed_ns < 24 * 3_600 * 1_000_000_000 {
        return None;
    }
    let h = elapsed_ns / (3_600 * 1_000_000_000);
    Some((1_000 + (h - 24) * 100).min(3_500))
}

/// Independent closed-form V3 adaptive threshold (in exact whole `1/600_000`-bps units -> truncated bps floor).
fn closed_form_v3_bps(mins_past_24h: i64, n_red: usize) -> Option<i64> {
    if mins_past_24h < 0 {
        return None;
    }
    let rate_bps_per_h = 40_i128 + 15_i128 * (n_red.min(10) as i128);
    // theta_bps = 1000 + floor(mins * rate_bps_per_h / 60), capped at 3500
    let added_bps = (i128::from(mins_past_24h) * rate_bps_per_h) / 60;
    let total = (1_000_i128 + added_bps).min(3_500);
    Some(total as i64)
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

/// Opens a Long position on `sym` with exact fill quantity `fill_qty` (in E8) after seeding sigma >= 12 bps & positive Binance oracle.
fn open_long_pos(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<i64, Box<dyn Error>> {
    let bq0 = 1_000 * E8;
    let bq1 = 5_000 * E8;
    let jump = px / 500;
    let obump = px / 250; // +40 bps impulse reset right after entry fill -> zero b_hat drift
    let seq = [
        ev_obbo(t0, sym, px, px + tick),
        ev_book(t0, sym, px, px + tick, bq0, bq0),
        ev_book(t0 + SEC, sym, px + jump, px + jump + tick, bq0, bq0),
        ev_book(t0 + 2 * SEC, sym, px, px + tick, bq0, bq0),
        ev_obbo(t0 + 2 * SEC, sym, px, px + tick),
        ev_obbo(t0 + 5 * SEC + 5 * MS, sym, px + obump, px + obump + tick),
        ev_otrade(
            t0 + 5 * SEC + 10 * MS,
            sym,
            Side::Long,
            px + obump,
            500 * E8,
        ),
        ev_book(t0 + 5 * SEC + 20 * MS, sym, px, px + tick, bq1, E8),
        ev_trade(t0 + 5 * SEC + 30 * MS, sym, Side::Short, px, bq1 + fill_qty),
        ev_obbo(t0 + 5 * SEC + 40 * MS, sym, px, px + tick),
        ev_book(t0 + 5 * SEC + 50 * MS, sym, px, px + tick, bq0, bq0),
    ];
    for ev in &seq {
        run.process_event(ev)?;
    }
    Ok(t0 + 5 * SEC + 50 * MS)
}

/// Completes a +17 bps TakeProfitSv win on `sym` starting from flat, clearing 5s/60s oracle windows cleanly.
fn push_long_tp_win(
    run: &mut AblationRunner,
    t0: i64,
    sym: &str,
    px: i64,
    tick: i64,
    fill_qty: i64,
) -> Result<i64, Box<dyn Error>> {
    let mut t = open_long_pos(run, t0, sym, px, tick, fill_qty)?;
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
    // Advance 120s so both 5s TFI and 60s EWMA reset completely between trades
    t += 120 * SEC;
    run.process_event(&ev_book(t, sym, px, px + tick, 1_000 * E8, 1_000 * E8))?;
    run.process_event(&ev_obbo(t, sym, px, px + tick))?;
    Ok(t + SEC)
}

#[test]
fn closed_form_theta_v1_v2_v3_and_1500_min_zero_drift_ramp() -> TestResult {
    // 1. Exact edge points for V1, V2, and V3 baseline (N_red=0, 4) across 23.99h .. 72.0h
    type EdgeVec = (i64, Option<i64>, Option<i64>, Option<i64>);
    let h_23_99 = 24 * HOUR - 36 * SEC; // 23.99h exact (86_364s)
    let edge_points: &[EdgeVec] = &[
        (h_23_99, None, None, None),
        (24 * HOUR - 1, None, None, None),
        (24 * HOUR, Some(1_500), Some(1_000), Some(1_000)),
        (29 * HOUR, Some(1_500), Some(1_500), Some(1_500)),
        (36 * HOUR, Some(1_500), Some(2_200), Some(2_200)),
        (49 * HOUR, Some(2_800), Some(3_500), Some(3_500)),
        (56 * HOUR, Some(3_500), Some(3_500), Some(3_500)),
        (72 * HOUR, Some(3_500), Some(3_500), Some(3_500)),
    ];

    for &(elapsed_ns, exp_v1, exp_v2, exp_v3_n4) in edge_points {
        check(
            theta_v1_bps(elapsed_ns) == exp_v1 && exp_v1 == closed_form_v1_bps(elapsed_ns),
            &format!("theta_v1_bps mismatch at elapsed_ns={elapsed_ns}"),
        )?;
        check(
            theta_v2_bps(elapsed_ns) == exp_v2 && exp_v2 == closed_form_v2_bps(elapsed_ns),
            &format!("theta_v2_bps mismatch at elapsed_ns={elapsed_ns}"),
        )?;
        let mins_past_24 = if elapsed_ns < HOUR_24 {
            -1
        } else {
            (elapsed_ns - HOUR_24) / MIN
        };
        check(
            closed_form_v3_bps(mins_past_24, 4) == exp_v3_n4,
            &format!("closed_form_v3_bps mismatch at elapsed_ns={elapsed_ns}"),
        )?;
    }

    // 2. V3 adaptive ramp stepped 1 minute at a time for 1,500 minutes across N_red = 0, 1, 4, 10 (+ N_red=25 cap)
    let base_ts = 1_000 * SEC;
    let test_cases: &[(usize, i64, i64, Option<i64>)] = &[
        // (n_red, expected_at_36h_720m, expected_at_49h_1500m, cap_minute_from_24h)
        (0, 1_480, 2_000, None), // 40 bps/h: +480 at 12h (36h), +1000 at 25h (49h)
        (1, 1_660, 2_375, None), // 55 bps/h: +660 at 12h (36h), +1375 at 25h (49h)
        (4, 2_200, 3_500, Some(1_500)), // 100 bps/h: +1200 at 12h (36h), +2500 -> exact 3500 cap at 1500m (49h)
        (10, 3_280, 3_500, Some(790)), // 190 bps/h: +2280 at 12h (36h), ceil(2500*60/190)=790m -> 3500 cap
        (25, 3_280, 3_500, Some(790)), // N_red clamped at 10
    ];

    for &(n_red, exp_36h, exp_49h, exp_cap_m) in test_cases {
        let mut st = CycleFlushState::new(CycleFlushVariant::V3);
        st.evaluate(base_ts, 2_000 * E8_128, 0, n_red, 0);
        // Check 23.99h remains None and Locked24h
        st.evaluate(base_ts + h_23_99, 2_000 * E8_128, 0, n_red, 0);
        check(
            st.phase == CyclePhase::Locked24h && st.active_theta_bps(h_23_99).is_none(),
            "V3 must stay Locked24h at 23.99h when G < G_early",
        )?;

        // Exact 24.0h transition -> 1000 bps
        let t24 = base_ts + HOUR_24;
        st.evaluate(t24, 2_000 * E8_128, 0, n_red, 0);
        check(
            st.phase == CyclePhase::Watching && st.active_theta_bps(HOUR_24) == Some(1_000),
            &format!("V3 N_red={n_red} at 24.0h must equal 1000 bps"),
        )?;

        // Step 1,500 individual 1-minute pulses with zero rounding drift
        for m in 1..=1_500_i64 {
            let tm = t24 + m * MIN;
            st.evaluate(tm, 2_000 * E8_128, 0, n_red, 0);
            let expected = closed_form_v3_bps(m, n_red);
            check(
                st.active_theta_bps(HOUR_24 + m * MIN) == expected,
                &format!(
                    "V3 N_red={n_red} minute {m} drift: got {:?}, expected {:?}",
                    st.active_theta_bps(HOUR_24 + m * MIN),
                    expected
                ),
            )?;
            if m == 720 {
                check(
                    expected == Some(exp_36h),
                    &format!("V3 N_red={n_red} at 36h expected {exp_36h}, got {expected:?}"),
                )?;
            }
        }
        check(
            st.active_theta_bps(49 * HOUR) == Some(exp_49h),
            &format!("V3 N_red={n_red} after 1500 mins (49h) expected {exp_49h}"),
        )?;
        // Before jumping to 72h, verify cap timestamp matches 49h state (None for N_red=0,1; Some for N_red>=4)
        let exp_cap_at_49h = if exp_49h >= 3_500 {
            exp_cap_m.map(|cm| t24 + cm * MIN)
        } else {
            None
        };
        check(
            st.v3_cap_reached_ts_ns == exp_cap_at_49h,
            &format!(
                "V3 N_red={n_red} 49h cap ts mismatch: got {:?}, exp {:?}",
                st.v3_cap_reached_ts_ns, exp_cap_at_49h
            ),
        )?;

        // Verify 72h also stays capped <= 3500
        st.evaluate(base_ts + 72 * HOUR, 2_000 * E8_128, 0, n_red, 0);
        check(
            st.active_theta_bps(72 * HOUR) == Some(closed_form_v3_bps(48 * 60, n_red).unwrap_or(0)),
            "V3 72h must stay <= 3500 cap",
        )?;
        let exp_cap_at_72h = if n_red == 1 {
            Some(t24 + 2_728 * MIN) // ceil(2500*60/55) = 2728m past 24h
        } else {
            exp_cap_m.map(|cm| t24 + cm * MIN)
        };
        check(
            st.v3_cap_reached_ts_ns == exp_cap_at_72h,
            &format!(
                "V3 N_red={n_red} 72h cap ts mismatch: got {:?}, exp {:?}",
                st.v3_cap_reached_ts_ns, exp_cap_at_72h
            ),
        )?;
        // Verify exact theta_v3_e6 accumulation without sub-bps residue for cap-free N_red=0,1
        if n_red == 0 {
            check(
                st.theta_v3_e6 == 2_920 * THETA_UNIT, // 1000 + 40 * 48 = 2920 at 72h
                "V3 N_red=0 72h exact e6 accumulator zero drift",
            )?;
        }
    }

    // 3. Verify exact integer cross-multiplied ratio inequalities (no float boundary error)
    check(
        ratio_bps_ceil(150_000_001, 1_000_000_000) == Some(1_501)
            && !ratio_within_theta_bps(150_000_001, 1_000_000_000, 1_500)
            && ratio_within_theta_bps(150_000_000, 1_000_000_000, 1_500),
        "1 wei above 15% boundary must fail exact cross-multiplication",
    )?;
    check(
        !ratio_within_theta_e6(100_000_001, 1_000_000_000, 1_000 * THETA_UNIT)
            && ratio_within_theta_e6(100_000_000, 1_000_000_000, 1_000 * THETA_UNIT),
        "1 wei above 10% V3 e6 boundary must fail",
    )?;

    Ok(())
}

#[test]
fn cycle_flush_closes_red_under_30m_preserves_green_and_handles_zero_reds() -> TestResult {
    // Part A: Normal cycle closes ALL red positions (including one opened < 30 min ago!) while keeping green position open.
    let dir_a = TempDirGuard::new("v4_cf_normal_green")?;
    let tier = CapitalTier::control2000(); // W_0 = $2000, G_min = $20 (V1/V2) / $30 (V3)
    let mut r_a = AblationRunner::with_policies_and_tiers(
        0.0,
        600,
        vec![&M4_V2_POLICY, &M4_V3_POLICY],
        &[tier],
    );
    r_a.enable_vaults(&dir_a.0)?;
    for sym in ["BTCUSDT", "SOLUSDT", "AVAXUSDT", "LINKUSDT", "NEARUSDT"] {
        r_a.process_event(&ev_spec(1, sym, 100_000, 10_000_000))?;
    }
    r_a.process_event(&ev_obbo(2, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_a.process_event(&ev_otrade(
        3,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    // Accumulate G_ciclo > $35 via 45 +17bps TP wins on SOLUSDT
    let mut t = 10 * SEC;
    for _ in 0..45 {
        t = push_long_tp_win(&mut r_a, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    // Open old red AVAXUSDT (~ 22h before flush): small loss -$0.80
    let t_cycle_anchor = 10 * SEC; // first BookL2 timestamp in runner
    t = open_long_pos(
        &mut r_a,
        t + 10 * SEC,
        "AVAXUSDT",
        100 * E8,
        100_000,
        200_000_000,
    )?;
    t += 5 * SEC;
    r_a.process_event(&ev_book(
        t,
        "AVAXUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 61_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Advance to t_anchor + 23h40m, then open green NEARUSDT (+9 bps mid > 5.5 bps taker exit fee -> net positive GREEN uPnL >= 0, < 10 bps min TP -> stays open!)
    // AND open young red LINKUSDT ONLY 10 minutes (< 30 min) before the 24h flush!
    t = t_cycle_anchor + HOUR_24 - 20 * MIN;
    t = open_long_pos(&mut r_a, t, "NEARUSDT", 100 * E8, 100_000, 200_000_000)?;
    t += 2 * SEC;
    r_a.process_event(&ev_book(
        t,
        "NEARUSDT",
        100 * E8 + 9_000_000,
        100 * E8 + 9_100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Young red LINKUSDT opened at 23h50m (only 10m < 30m before flush!)
    t = t_cycle_anchor + HOUR_24 - 10 * MIN;
    t = open_long_pos(&mut r_a, t, "LINKUSDT", 100 * E8, 100_000, 200_000_000)?;
    t += 2 * SEC;
    r_a.process_event(&ev_book(
        t,
        "LINKUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 61_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Trigger at 24h00m05s -> V2 starts TakerClose immediately; V3 starts Armed/Maker (since r ~ 4.8% = 480 bps > 300 bps, wait: let's lower LINK/AVAX red cost to ~ $1.60 / $35 = ~4.5% -> then advance +31s so V3 Maker window hits Taker or match Maker BBO!)
    // With total red ~ -$1.60 and G_ciclo ~ $35 -> ratio r ~ 4.6% <= 10% (1000 bps).
    // For V3: let's match V3 Maker orders with a Short Trade at BBO at +10s so V3 fills passively, then let a pulse pass!
    let t_24 = t_cycle_anchor + HOUR_24 + 5 * SEC;
    r_a.process_event(&ev_book(
        t_24,
        "AVAXUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 61_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Next tick executes V2 TakerClose immediately; V3 enters ARMED (since r > 300 bps) -> rebound or 30m stall or 30s Maker fallback!
    // Trigger V3 30m stall / clean book: advance 31 min on LINKUSDT still at same red price (V3 fires 30m stall timeout -> StartMakerExec)
    r_a.process_event(&ev_book(
        t_24 + 31 * MIN,
        "LINKUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 61_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Advance +31s so V3 30s Maker window falls back cleanly to TakerClose, then 1 final tick to settle V3
    r_a.process_event(&ev_book(
        t_24 + 31 * MIN + 31 * SEC,
        "AVAXUSDT",
        99 * E8 + 60_000_000,
        99 * E8 + 61_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let final_ts = t_24 + 31 * MIN + 32 * SEC;
    r_a.process_event(&ev_book(
        final_ts,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let sum_a = r_a.finish(0)?;
    check(sum_a.global_max_abs_drift_e8 == 0, "Part A drift must be 0")?;

    for (vdir, exp_reason) in [
        ("M4_CycleV2", ExitReason::CycleFlushV2),
        ("M4_CycleV3", ExitReason::CycleFlushV3),
    ] {
        let trs: Vec<VaultTradeRecord> =
            fs::read_to_string(dir_a.0.join(vdir).join("trades.jsonl"))?
                .lines()
                .filter(|l| !l.trim().is_empty())
                .map(serde_json::from_str)
                .collect::<Result<Vec<_>, _>>()?;
        let avax = trs
            .iter()
            .find(|x| x.symbol == "AVAXUSDT")
            .ok_or("missing AVAX")?;
        let link = trs
            .iter()
            .find(|x| x.symbol == "LINKUSDT")
            .ok_or("missing LINK")?;
        let near = trs
            .iter()
            .find(|x| x.symbol == "NEARUSDT")
            .ok_or("missing NEAR")?;
        check(
            avax.exit_reason == exp_reason
                && link.exit_reason == exp_reason
                && link.hold_ns < 45 * MIN // opened 10m before flush (no 30m grace exclusion)
                && near.exit_reason == ExitReason::EndOfStreamMtm,
            &format!(
                "{vdir}: both red AVAX & young red LINK must close with {exp_reason:?}, green NEAR stays until EOF; got avax={:?} link={:?} near={:?}",
                avax.exit_reason, link.exit_reason, near.exit_reason
            ),
        )?;

        let ev_raw = fs::read_to_string(dir_a.0.join(vdir).join("events.jsonl"))?;
        let cf = ev_raw
            .lines()
            .filter(|l| !l.trim().is_empty())
            .filter_map(|l| serde_json::from_str::<serde_json::Value>(l).ok())
            .find(|v| v["event_type"] == "cycle_flush")
            .ok_or("missing CycleFlush event")?;
        let g = i128::from(cf["g_cycle_e8"].as_i64().ok_or("g_cycle_e8")?);
        let rc = i128::from(
            cf["actual_red_cost_e8"]
                .as_i64()
                .ok_or("actual_red_cost_e8")?,
        );
        let np = i128::from(cf["net_post_e8"].as_i64().ok_or("net_post_e8")?);
        let vt = i128::from(
            cf["vault_transfer_e8"]
                .as_i64()
                .ok_or("vault_transfer_e8")?,
        );
        let cr = i128::from(
            cf["capital_retained_e8"]
                .as_i64()
                .ok_or("capital_retained_e8")?,
        );
        let op_a = i128::from(
            cf["op_wallet_after_e8"]
                .as_i64()
                .ok_or("op_wallet_after_e8")?,
        );
        let vl_a = i128::from(
            cf["vault_locked_after_e8"]
                .as_i64()
                .ok_or("vault_locked_after_e8")?,
        );
        let reds = cf["reds_closed"].as_u64().ok_or("reds_closed")?;
        let d = i128::from(cf["drift_e8"].as_i64().ok_or("drift_e8")?);
        check(
            reds == 2
                && d == 0
                && vt == g / 2
                && np == g - rc
                && cr == np - vt
                && vl_a == vt
                && op_a == tier.initial_wallet_e8() + np - vt,
            &format!(
                "{vdir}: exact 50%/r/(50%-r) conservation mismatch: g={g} rc={rc} np={np} vt={vt} cr={cr} op={op_a} vl={vl_a} reds={reds} drift={d}"
            ),
        )?;
    }

    // Part B: Cycle with 0 red positions -> immediate flush & exact 50% Vault / 50% Capital split
    let dir_b = TempDirGuard::new("v4_cf_zero_red")?;
    let mut r_b = AblationRunner::with_policies_and_tiers(
        0.0,
        0,
        vec![&M1_V1_POLICY, &M4_V3_POLICY],
        &[tier],
    );
    r_b.enable_vaults(&dir_b.0)?;
    r_b.process_event(&ev_spec(1, "BTCUSDT", 100_000, 100_000))?;
    r_b.process_event(&ev_spec(2, "SOLUSDT", 100_000, 10_000_000))?;
    r_b.process_event(&ev_spec(3, "ZETAUSDT", 10_000, 10_000_000))?;
    r_b.process_event(&ev_obbo(4, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    r_b.process_event(&ev_otrade(
        5,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    let mut tb = 10 * SEC;
    for _ in 0..45 {
        tb = push_long_tp_win(&mut r_b, tb, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        tb = push_long_tp_win(&mut r_b, tb, "ZETAUSDT", E8, 10_000, 5_000 * E8)?;
    }
    let t_flush = 10 * SEC + HOUR_24 + 300 * SEC;
    r_b.process_event(&ev_book(
        t_flush,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    r_b.process_event(&ev_book(
        t_flush + SEC,
        "ZETAUSDT",
        E8,
        E8 + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    let sum_b = r_b.finish(0)?;
    check(sum_b.global_max_abs_drift_e8 == 0, "Part B zero drift")?;

    for vdir in ["M1_CycleV1", "M4_CycleV3"] {
        let cf = fs::read_to_string(dir_b.0.join(vdir).join("events.jsonl"))?
            .lines()
            .filter(|l| !l.trim().is_empty())
            .filter_map(|l| serde_json::from_str::<serde_json::Value>(l).ok())
            .find(|v| v["event_type"] == "cycle_flush")
            .ok_or("missing zero-red CycleFlush")?;
        let g = i128::from(cf["g_cycle_e8"].as_i64().ok_or("g_cycle_e8")?);
        let rc = i128::from(
            cf["actual_red_cost_e8"]
                .as_i64()
                .ok_or("actual_red_cost_e8")?,
        );
        let np = i128::from(cf["net_post_e8"].as_i64().ok_or("net_post_e8")?);
        let vt = i128::from(
            cf["vault_transfer_e8"]
                .as_i64()
                .ok_or("vault_transfer_e8")?,
        );
        let cr = i128::from(
            cf["capital_retained_e8"]
                .as_i64()
                .ok_or("capital_retained_e8")?,
        );
        let reds = cf["reds_closed"].as_u64().ok_or("reds_closed")?;
        let mf = cf["maker_fills"].as_u64().ok_or("maker_fills")?;
        let tf = cf["taker_fills"].as_u64().ok_or("taker_fills")?;
        let d = i128::from(cf["drift_e8"].as_i64().ok_or("drift_e8")?);
        check(
            reds == 0
                && rc == 0
                && mf == 0
                && tf == 0
                && d == 0
                && np == g
                && vt == g / 2
                && cr == g - vt,
            &format!("{vdir} zero-red flush mismatch: g={g} vt={vt} cr={cr} reds={reds}"),
        )?;
    }

    Ok(())
}

#[test]
fn hwm_lock_after_isolated_liquidation_partial_and_full_recovery() -> TestResult {
    // 1. Direct closed-form + PortfolioLedger verification covering exact boundary transitions
    let w0 = 2_000 * E8_128;
    // Below W0 after IsolatedLiquidation: G = +$30, op_after = $1980 <= $2000 -> transfer = 0
    let s1 = compute_cycle_settlement(w0, 1_980 * E8_128, 30 * E8_128, 0);
    check(
        s1.vault_transfer_e8 == 0 && s1.capital_retained_e8 == 30 * E8_128,
        "op_after <= W0 must lock vault_transfer at 0",
    )?;
    // Partial recovery: op_after = $2010 ($10 above W0), G = +$30 (G/2 = $15) -> transfer clamped at $10
    let s2 = compute_cycle_settlement(w0, 2_010 * E8_128, 30 * E8_128, 0);
    check(
        s2.vault_transfer_e8 == 10 * E8_128 && s2.capital_retained_e8 == 20 * E8_128,
        "partial recovery must clamp vault_transfer at op_after - W0 ($10)",
    )?;
    // Full recovery: op_after = $2035 ($35 above W0), G = +$30 (G/2 = $15) -> transfer exact $15
    let s3 = compute_cycle_settlement(w0, 2_035 * E8_128, 30 * E8_128, 0);
    check(
        s3.vault_transfer_e8 == 15 * E8_128 && s3.capital_retained_e8 == 15 * E8_128,
        "full recovery must transfer exact G/2 ($15)",
    )?;

    // Verify PortfolioLedger HWM after IsolatedLiquidation keeps drift == 0, drops wallet < W0, clamps w_op == W0
    let mut ledger = PortfolioLedger::new(ArmId::M4CycleV2, CapitalTier::control2000());
    ledger.apply_entry_fill("SOLUSDT", Side::Long, 100 * E8, 3 * E8, false, SEC)?;
    let _ = ledger.check_isolated_liquidation("SOLUSDT", 75 * E8, 2 * SEC)?;
    check(
        ledger.drift_e8()? == 0
            && ledger.wallet_e8 < w0
            && ledger.w_op_e8() == w0
            && ledger.cycle_meta.compound_e8 == 0,
        "IsolatedLiquidation must keep drift==0, drop wallet < W0, clamp w_op==W0 and compound_e8==0",
    )?;

    // 2. Full E2E multi-cycle HWM Lock inside AblationRunner across 4 consecutive cycles
    let dir = TempDirGuard::new("v4_cf_hwm_e2e")?;
    let tier = CapitalTier::control2000(); // W_0 = $2000, clip = $656.25, 5x margin = $131.25
    let mut run = AblationRunner::with_policies_and_tiers(
        4.0, // 4ms RTT lets us crash AVAXUSDT during Cycle 1 TakerClose dispatch!
        0,
        vec![&M4_V2_POLICY],
        &[tier],
    );
    run.enable_vaults(&dir.0)?;
    for sym in ["BTCUSDT", "SOLUSDT", "AVAXUSDT"] {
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

    // Cycle 1: 30 TP wins (~+$23.50 >= G_min $20), open AVAXUSDT (~3.0 units = $300 notional = $60 margin) with small -10bps red
    let mut t = 10 * SEC;
    for _ in 0..30 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    let t_c1_start = 10 * SEC;
    t = open_long_pos(
        &mut run,
        t + 10 * SEC,
        "AVAXUSDT",
        100 * E8,
        100_000,
        300_000_000,
    )?;
    t += 5 * SEC;
    run.process_event(&ev_book(
        t,
        "AVAXUSDT",
        99 * E8 + 90_000_000,
        99 * E8 + 91_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // At 24h: M4_CycleV2 triggers StartTakerExec (RTT=4ms). At +2ms before RTT fills, AVAXUSDT crashes -21% -> IsolatedLiquidation (-$60)!
    let t_c1_flush = t_c1_start + HOUR_24 + 5 * SEC;
    run.process_event(&ev_book(
        t_c1_flush,
        "AVAXUSDT",
        99 * E8 + 90_000_000,
        99 * E8 + 91_000_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t_c1_flush + 2 * MS,
        "AVAXUSDT",
        78 * E8,
        78 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    // Advance > 30m cooldown so AVAXUSDT cooldown resets too, check Cycle 2 starts ~$1964 (< W_0)
    t = t_c1_flush + 35 * MIN;
    run.process_event(&ev_book(
        t,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Cycle 2 (~$1964, -$36 underwater): 27 TP wins (~+$21 >= G_min $19.64), 0 reds -> op_after ~$1985 <= W_0 -> HWM Lock transfer = 0!
    let t_c2_start = t_c1_flush + 2 * MS;
    for _ in 0..27 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    let t_c2_flush = t_c2_start + HOUR_24 + 5 * SEC;
    run.process_event(&ev_book(
        t_c2_flush,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Cycle 3 (~$1985, -$15 underwater): 28 TP wins (~+$22 >= G_min, G/2 ~$11), 0 reds -> op_after ~$2007 -> partial transfer clamped at ~$7 = op_after - W0!
    t = t_c2_flush + 10 * SEC;
    for _ in 0..28 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    let t_c3_flush = t_c2_flush + HOUR_24 + 5 * SEC;
    run.process_event(&ev_book(
        t_c3_flush,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    // Cycle 4 ($2000 == W_0): 28 TP wins (~+$22, G/2 ~$11), 0 reds -> full recovery transfer == G/2!
    t = t_c3_flush + 10 * SEC;
    for _ in 0..28 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    let t_c4_flush = t_c3_flush + HOUR_24 + 5 * SEC;
    run.process_event(&ev_book(
        t_c4_flush,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let sum = run.finish(0)?;
    check(
        sum.global_max_abs_drift_e8 == 0,
        "E2E HWM multi-cycle zero drift",
    )?;

    let mut cycles: Vec<(u64, i128, i128, i128, i128)> = Vec::new();
    for line in fs::read_to_string(dir.0.join("M4_CycleV2/events.jsonl"))?
        .lines()
        .filter(|l| !l.trim().is_empty())
    {
        let ev: serde_json::Value = serde_json::from_str(line)?;
        if ev["event_type"] == "cycle_flush" {
            let drift = i128::from(ev["drift_e8"].as_i64().ok_or("drift_e8")?);
            check(drift == 0, "CycleFlush event zero drift")?;
            cycles.push((
                ev["cycle_num"].as_u64().ok_or("cycle_num")?,
                i128::from(ev["g_cycle_e8"].as_i64().ok_or("g_cycle_e8")?),
                i128::from(
                    ev["vault_transfer_e8"]
                        .as_i64()
                        .ok_or("vault_transfer_e8")?,
                ),
                i128::from(
                    ev["op_wallet_after_e8"]
                        .as_i64()
                        .ok_or("op_wallet_after_e8")?,
                ),
                i128::from(
                    ev["vault_locked_after_e8"]
                        .as_i64()
                        .ok_or("vault_locked_after_e8")?,
                ),
            ));
        }
    }
    check(
        cycles.len() == 4,
        &format!(
            "expected 4 CycleFlush events across HWM test, got {}",
            cycles.len()
        ),
    )?;
    // Cycle 1 (post-IsolatedLiquidation op < W0): transfer == 0
    check(
        cycles[0].0 == 1 && cycles[0].2 == 0 && cycles[0].3 < w0 && cycles[0].4 == 0,
        &format!("Cycle 1 post-liq HWM lock failed: {:?}", cycles[0]),
    )?;
    // Cycle 2 (profitable G >= G_min while op_after < W0): HWM keeps transfer == 0
    check(
        cycles[1].0 == 2
            && cycles[1].1 > 0
            && cycles[1].2 == 0
            && cycles[1].3 < w0
            && cycles[1].4 == 0,
        &format!("Cycle 2 underwater HWM lock failed: {:?}", cycles[1]),
    )?;
    // Cycle 3 (partial recovery: 0 < vt < G/2 and op_wallet_after == W0): exact clamp!
    check(
        cycles[2].0 == 3
            && cycles[2].2 > 0
            && cycles[2].2 < cycles[2].1 / 2
            && cycles[2].3 == w0
            && cycles[2].4 == cycles[2].2,
        &format!("Cycle 3 partial HWM clamp failed: {:?}", cycles[2]),
    )?;
    // Cycle 4 (full recovery: op == W0 at start -> exact 50% G/2 transfer)
    check(
        cycles[3].0 == 4
            && cycles[3].2 == cycles[3].1 / 2
            && cycles[3].3 == w0 + cycles[3].1 - cycles[3].2
            && cycles[3].4 == cycles[2].4 + cycles[3].2,
        &format!(
            "Cycle 4 full HWM recovery exact 50% failed: {:?}",
            cycles[3]
        ),
    )?;
    Ok(())
}

#[test]
fn post_ceiling_limbo_regime_monotonic_without_forced_close() -> TestResult {
    // 1. Unit tests for V1 (cap at 56h), V2 (cap at 49h), and V3 (cap at v3_cap_reached_ts_ns)
    let w_op = 2_000 * E8_128;
    let g_e8 = 40 * E8_128;
    let l_red_40pct = 16 * E8_128; // r = 40% > theta_cap = 35%
    let t0 = 10_000 * SEC;

    // V1: cap reached at 56h
    let mut v1 = CycleFlushState::new(CycleFlushVariant::V1);
    check(
        v1.evaluate(t0, w_op, g_e8, 2, l_red_40pct) == CycleEvalAction::None,
        "V1 init",
    )?;
    v1.evaluate(t0 + 55 * HOUR, w_op, g_e8, 2, l_red_40pct);
    check(
        v1.limbo_ns == 0 && v1.phase != CyclePhase::ExecutingMaker,
        "V1 pre-56h limbo must stay 0 with no forced close",
    )?;
    v1.evaluate(t0 + 56 * HOUR, w_op, g_e8, 2, l_red_40pct);
    check(v1.limbo_ns == 0, "V1 exact 56h limbo starts from 0")?;
    v1.evaluate(t0 + 58 * HOUR, w_op, g_e8, 2, l_red_40pct);
    let t1_l = v1.limbo_ns;
    v1.evaluate(t0 + 60 * HOUR, w_op, g_e8, 2, l_red_40pct);
    check(
        t1_l == 2 * i128::from(HOUR)
            && v1.limbo_ns == 4 * i128::from(HOUR)
            && v1.cycles_completed == 0
            && v1.phase == CyclePhase::Watching,
        "V1 post-56h limbo accumulates monotonically without forced close",
    )?;

    // V2: cap reached at 49h
    let mut v2 = CycleFlushState::new(CycleFlushVariant::V2);
    v2.evaluate(t0, w_op, g_e8, 2, l_red_40pct);
    v2.evaluate(t0 + 48 * HOUR, w_op, g_e8, 2, l_red_40pct);
    check(v2.limbo_ns == 0, "V2 pre-49h limbo must stay 0")?;
    v2.evaluate(t0 + 51 * HOUR, w_op, g_e8, 2, l_red_40pct);
    check(
        v2.limbo_ns == 2 * i128::from(HOUR) && v2.phase == CyclePhase::Watching,
        "V2 post-49h limbo equals exact 2h without forced close",
    )?;

    // V3 with N_red = 10 -> cap reached at 24h + 790m (37h10m), NOT 49h!
    let mut v3 = CycleFlushState::new(CycleFlushVariant::V3);
    v3.evaluate(t0, w_op, g_e8, 10, l_red_40pct);
    let expected_cap = t0 + HOUR_24 + 790 * MIN;
    v3.evaluate(expected_cap - MIN, w_op, g_e8, 10, l_red_40pct);
    check(
        v3.v3_cap_reached_ts_ns.is_none() && v3.limbo_ns == 0,
        "V3 before v3_cap_reached_ts_ns must have limbo == 0",
    )?;
    v3.evaluate(expected_cap + 60 * MIN, w_op, g_e8, 10, l_red_40pct);
    check(
        v3.v3_cap_reached_ts_ns == Some(expected_cap)
            && v3.limbo_ns == i128::from(HOUR)
            && v3.phase == CyclePhase::Watching,
        "V3 limbo starts monotonically from exact v3_cap_reached_ts_ns",
    )?;

    // 2. E2E Runner limbo verification (V1 vs V2 vs V3 at t=72h with red cost ~45% > 35% cap -> 0 forced closes, monotonic limbo_secs)
    let dir = TempDirGuard::new("v4_cf_limbo_e2e")?;
    let tier = CapitalTier::control2000();
    let mut run = AblationRunner::with_policies_and_tiers(
        0.0,
        3_600,
        vec![&M4_V1_POLICY, &M4_V2_POLICY, &M4_V3_POLICY],
        &[tier],
    );
    run.enable_vaults(&dir.0)?;
    for sym in ["BTCUSDT", "SOLUSDT", "AVAXUSDT"] {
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

    let mut tr = 10 * SEC;
    let t_start = 10 * SEC;
    for _ in 0..45 {
        tr = push_long_tp_win(&mut run, tr, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    // Open red AVAXUSDT losing ~ -$15.75 vs G ~ $35 (r ~ 45% > 35% cap, Dist.Liq ~ 15% safe from liquidation)
    tr = open_long_pos(
        &mut run,
        tr + 10 * SEC,
        "AVAXUSDT",
        100 * E8,
        100_000,
        350_000_000,
    )?;
    tr += 5 * SEC;
    run.process_event(&ev_book(
        tr,
        "AVAXUSDT",
        95 * E8,
        95 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    let mut last_pulse = None;
    let mut prev_limbo_v1 = 0.0_f64;
    for h in [48_i64, 52, 56, 60, 70, 72] {
        let th = t_start + h * HOUR;
        if let Some(p) = run.process_event(&ev_book(
            th,
            "AVAXUSDT",
            95 * E8,
            95 * E8 + 100_000,
            1_000 * E8,
            1_000 * E8,
        ))? {
            if let Some(s_v1) = p.snapshots.iter().find(|s| s.arm == ArmId::M4CycleV1) {
                let l = s_v1.cycle_flush.as_ref().map_or(0.0, |c| c.limbo_secs);
                check(
                    l >= prev_limbo_v1,
                    "limbo_secs must be monotonic non-decreasing",
                )?;
                prev_limbo_v1 = l;
            }
            last_pulse = Some(p);
        }
    }
    let pulse_72h = last_pulse.ok_or("expected pulse at 72h")?;
    for snap in &pulse_72h.snapshots {
        let tel = snap
            .cycle_flush
            .as_ref()
            .ok_or("missing pulse cycle_flush")?;
        check(
            tel.cycles_completed == 0
                && tel.red_positions_count == 1
                && tel.theta_bps == Some(3_500)
                && tel.ratio_bps.is_some_and(|rb| rb > 3_500)
                && tel.limbo_secs > 0.0,
            &format!(
                "{:?} pulse@72h: expected open red post-ceiling limbo without flush, got {:?}",
                snap.arm, tel
            ),
        )?;
        match snap.arm {
            ArmId::M4CycleV1 => check(
                (tel.limbo_hours - 16.0).abs() < 0.01,
                &format!(
                    "M4CycleV1 expected 16.0h limbo at 72h, got {}",
                    tel.limbo_hours
                ),
            )?,
            ArmId::M4CycleV2 => check(
                (tel.limbo_hours - 23.0).abs() < 0.01,
                &format!(
                    "M4CycleV2 expected 23.0h limbo at 72h, got {}",
                    tel.limbo_hours
                ),
            )?,
            ArmId::M4CycleV3 => check(
                (tel.limbo_hours - (152.0 / 60.0)).abs() < 0.05,
                &format!(
                    "M4CycleV3 N_red=1 expected ~2.53h limbo at 72h, got {}",
                    tel.limbo_hours
                ),
            )?,
            _ => {}
        }
    }

    let summary = run.finish(0)?;
    check(summary.global_max_abs_drift_e8 == 0, "E2E limbo zero drift")?;
    for p in &summary.portfolios {
        let tel = p.cycle_flush.as_ref().ok_or("missing cycle_flush")?;
        check(
            tel.cycles_completed == 0 && tel.theta_bps == Some(3_500) && tel.limbo_secs > 0.0,
            &format!("{:?}: expected summary limbo without Cycle flush", p.arm),
        )?;
    }
    Ok(())
}

#[test]
fn full_9_arms_9_vaults_27_portfolios_24_symbols_e2e() -> TestResult {
    let dir = TempDirGuard::new("v4_27_portfolios_e2e")?;
    let tiers = [
        CapitalTier::micro64(),
        CapitalTier::from_usd(500),
        CapitalTier::control2000(),
    ];
    let mut run = AblationRunner::with_tiers(0.0, 600, &tiers);
    run.enable_vaults(&dir.0)?;

    // Build full 24-symbol universe (all 23 tradeable union + BTCUSDT)
    let union = all_v13_tradeable_union();
    let mut syms_24: BTreeSet<&str> = union.iter().copied().collect();
    syms_24.insert(ORACLE_SYMBOL);
    check(
        syms_24.len() == 24 && union.len() == 23,
        &format!(
            "expected 23 tradeable + BTCUSDT = 24 symbols, got {}/{}",
            union.len(),
            syms_24.len()
        ),
    )?;

    for (idx, sym) in syms_24.iter().enumerate() {
        let (tk, st) = if *sym == "ZETAUSDT" || *sym == "1000PEPEUSDT" {
            (10_000, 10_000_000)
        } else {
            (100_000, 10_000_000)
        };
        run.process_event(&ev_spec((idx as i64) + 1, sym, tk, st))?;
    }
    run.process_event(&ev_obbo(100, ORACLE_SYMBOL, 50_000 * E8, 50_001 * E8))?;
    run.process_event(&ev_otrade(
        101,
        ORACLE_SYMBOL,
        Side::Long,
        50_000 * E8,
        10 * E8,
    ))?;

    // Disjoint witnesses across all 3 universes:
    // - SOLUSDT: STANDARD_12 \ HIVOL_12 (M3_* & M4_* trade; M1_* excludes)
    // - ZETAUSDT: HIVOL_12 \ UNIVERSE_18 (M1_* trades; M3_* & M4_* exclude)
    // - AAVEUSDT: EXTRA_6 \ (STANDARD_12 U HIVOL_12) (M4_* trades; M1_* & M3_* exclude)
    check(
        STANDARD_12.contains(&"SOLUSDT")
            && !HIVOL_12.contains(&"SOLUSDT")
            && HIVOL_12.contains(&"ZETAUSDT")
            && !UNIVERSE_18.contains(&"ZETAUSDT")
            && EXTRA_6.contains(&"AAVEUSDT")
            && !STANDARD_12.contains(&"AAVEUSDT")
            && !HIVOL_12.contains(&"AAVEUSDT"),
        "universe witness invariants failed",
    )?;

    let mut t = 10 * SEC;
    let t_anchor = t;
    for _ in 0..45 {
        t = push_long_tp_win(&mut run, t, "SOLUSDT", 100 * E8, 100_000, 1_000 * E8)?;
        t = push_long_tp_win(&mut run, t, "ZETAUSDT", E8, 10_000, 5_000 * E8)?;
        t = push_long_tp_win(&mut run, t, "AAVEUSDT", 100 * E8, 100_000, 1_000 * E8)?;
    }
    // Emit pulse and cross 24h past ALL universes' anchor timestamps (M1 anchors at ZETAUSDT ~145s later than SOLUSDT)
    let t24 = t_anchor + HOUR_24 + 600 * SEC;
    run.process_event(&ev_book(
        t24,
        "SOLUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t24 + SEC,
        "ZETAUSDT",
        E8,
        E8 + 10_000,
        5_000 * E8,
        5_000 * E8,
    ))?;
    run.process_event(&ev_book(
        t24 + 2 * SEC,
        "AAVEUSDT",
        100 * E8,
        100 * E8 + 100_000,
        1_000 * E8,
        1_000 * E8,
    ))?;

    let summary: AblationSummary = run.finish(0)?;
    check(
        summary.m_cum_ref == 321
            && summary.specs_loaded == 24
            && summary.portfolios.len() == 27
            && summary.global_max_abs_drift_e8 == 0,
        &format!(
            "24-sym 9x3 summary check failed: m_cum_ref={} specs={} portfolios={} drift={}",
            summary.m_cum_ref,
            summary.specs_loaded,
            summary.portfolios.len(),
            summary.global_max_abs_drift_e8
        ),
    )?;

    // All 8 causal differentials populated across all 3 tiers with exact arithmetic reconciliation
    let diffs = [
        (
            "m1_v1_minus_m1_ref",
            ArmId::M1CycleV1,
            ArmId::M1Ref,
            &summary.m1_v1_minus_m1_ref,
        ),
        (
            "m1_v2_minus_m1_ref",
            ArmId::M1CycleV2,
            ArmId::M1Ref,
            &summary.m1_v2_minus_m1_ref,
        ),
        (
            "m1_v3_minus_m1_ref",
            ArmId::M1CycleV3,
            ArmId::M1Ref,
            &summary.m1_v3_minus_m1_ref,
        ),
        (
            "m4_v1_minus_m4_ref",
            ArmId::M4CycleV1,
            ArmId::M4Ref,
            &summary.m4_v1_minus_m4_ref,
        ),
        (
            "m4_v2_minus_m4_ref",
            ArmId::M4CycleV2,
            ArmId::M4Ref,
            &summary.m4_v2_minus_m4_ref,
        ),
        (
            "m4_v3_minus_m4_ref",
            ArmId::M4CycleV3,
            ArmId::M4Ref,
            &summary.m4_v3_minus_m4_ref,
        ),
        (
            "m1_ref_minus_m3_ref",
            ArmId::M1Ref,
            ArmId::M3Ref,
            &summary.m1_ref_minus_m3_ref,
        ),
        (
            "m4_ref_minus_m3_ref",
            ArmId::M4Ref,
            ArmId::M3Ref,
            &summary.m4_ref_minus_m3_ref,
        ),
    ];
    for (lbl, arm_a, arm_b, dvec) in diffs {
        check(
            dvec.len() == 3,
            &format!("differential {lbl} expected 3 tiers, got {}", dvec.len()),
        )?;
        for (tier, dm) in dvec {
            let pa = summary
                .portfolios
                .iter()
                .find(|p| p.arm == arm_a && p.tier == *tier)
                .ok_or("missing arm_a in differential")?;
            let pb = summary
                .portfolios
                .iter()
                .find(|p| p.arm == arm_b && p.tier == *tier)
                .ok_or("missing arm_b in differential")?;
            let exp_net = ((pa.realized_net_e8 - pb.realized_net_e8) as f64) / (SCALE_E8 as f64);
            let exp_eq = ((pa.equity_mtm_e8 - pb.equity_mtm_e8) as f64) / (SCALE_E8 as f64);
            check(
                (dm.net_usd_diff - exp_net).abs() < 1e-9
                    && (dm.equity_mtm_usd_diff - exp_eq).abs() < 1e-9,
                &format!("differential {lbl}@{tier} arithmetic mismatch"),
            )?;
        }
    }

    let sum_all: VaultSummaryAll =
        serde_json::from_str(&fs::read_to_string(dir.0.join("summary_all.json"))?)?;
    let latest: VaultLatestState =
        serde_json::from_str(&fs::read_to_string(dir.0.join("latest_state.json"))?)?;
    check(
        sum_all.arm_vaults.len() == 9
            && sum_all.global_max_abs_drift_e8 == 0
            && latest.snapshots.len() == 27
            && latest.global_max_abs_drift_e8 == 0,
        "9-vault summary_all / latest_state checks failed",
    )?;

    for arm in ArmId::ALL {
        let pol = policy_for(arm);
        let vdir = pol.vault_dir_name();
        let arm_json = format!("{arm:?}");
        let is_cycle = pol.cycle_flush_variant().is_some();
        let adir = dir.0.join(vdir);
        let allowed: BTreeSet<&str> = pol.allowed_symbols().iter().copied().collect();

        // Zero cross-vault contamination in trades.jsonl + universe isolation
        let trs: Vec<VaultTradeRecord> = fs::read_to_string(adir.join("trades.jsonl"))?
            .lines()
            .filter(|l| !l.trim().is_empty())
            .map(|l| -> Result<VaultTradeRecord, Box<dyn Error>> {
                let raw: serde_json::Value = serde_json::from_str(l)?;
                check(
                    raw["arm"] == arm_json,
                    &format!("cross-contamination in {vdir}/trades.jsonl"),
                )?;
                Ok(serde_json::from_str(l)?)
            })
            .collect::<Result<Vec<_>, _>>()?;
        check(!trs.is_empty(), &format!("{vdir} expected trades"))?;
        for tr in &trs {
            check(
                allowed.contains(tr.symbol.as_str()) && tr.drift_e8 == 0,
                &format!("{vdir} traded forbidden symbol {} or had drift", tr.symbol),
            )?;
        }

        // events.jsonl: CycleFlush emitted ONLY on Cycle arms (all 3 tiers!), never on Ref arms
        let mut cf_tiers = BTreeSet::new();
        for line in fs::read_to_string(adir.join("events.jsonl"))?
            .lines()
            .filter(|l| !l.trim().is_empty())
        {
            let raw: serde_json::Value = serde_json::from_str(line)?;
            check(
                raw["arm"] == arm_json,
                &format!("cross-contamination in {vdir}/events.jsonl"),
            )?;
            if raw["event_type"] == "cycle_flush" {
                let tier_val: CapitalTier = serde_json::from_value(raw["tier"].clone())?;
                let vt = i128::from(raw["vault_transfer_e8"].as_i64().ok_or("vt")?);
                let gc = i128::from(raw["g_cycle_e8"].as_i64().ok_or("gc")?);
                let dr = i128::from(raw["drift_e8"].as_i64().ok_or("dr")?);
                check(
                    dr == 0 && vt == gc / 2,
                    &format!("{vdir} CycleFlush conservation mismatch"),
                )?;
                cf_tiers.insert(tier_val);
            }
        }
        if is_cycle {
            check(
                cf_tiers.len() == 3,
                &format!(
                    "{vdir} expected CycleFlush event across all 3 tiers, got {}",
                    cf_tiers.len()
                ),
            )?;
        } else {
            check(
                cf_tiers.is_empty(),
                &format!("Ref arm {vdir} must never emit CycleFlush event"),
            )?;
        }

        // regime_1m.jsonl + summary.json zero contamination & zero drift
        let mut has_reg = false;
        for line in fs::read_to_string(adir.join("regime_1m.jsonl"))?
            .lines()
            .filter(|l| !l.trim().is_empty())
        {
            has_reg = true;
            let raw: serde_json::Value = serde_json::from_str(line)?;
            check(
                raw["arm"] == arm_json,
                &format!("cross-contamination in {vdir}/regime_1m.jsonl"),
            )?;
            let reg: VaultRegimeRecord = serde_json::from_str(line)?;
            check(
                reg.tiers.len() == 3 && reg.symbols.len() == allowed.len(),
                &format!("{vdir} regime tiers/symbols mismatch"),
            )?;
        }
        check(has_reg, &format!("{vdir} missing regime_1m.jsonl records"))?;
        let asum: VaultArmSummary =
            serde_json::from_str(&fs::read_to_string(adir.join("summary.json"))?)?;
        check(
            asum.arm == arm && asum.tiers.len() == 3 && asum.max_abs_drift_e8 == 0,
            &format!("{vdir} summary.json mismatch"),
        )?;
    }

    Ok(())
}
