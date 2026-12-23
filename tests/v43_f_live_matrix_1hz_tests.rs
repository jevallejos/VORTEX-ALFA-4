use std::error::Error;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::{json, Value};
use vortex_alfa::application::ablation_runner::AblationRunner;
use vortex_alfa::domain::error::DomainError;
use vortex_alfa::domain::signals::ablation_types::{CapitalTier, LiveEvent};
use vortex_alfa::domain::types::SCALE_E8;
use vortex_alfa::interfaces::cli_paper_live::run_paper_live_ablation;

const E8: i64 = SCALE_E8 as i64;

struct TempDirGuard(PathBuf);

impl TempDirGuard {
    fn new(prefix: &str) -> Result<Self, Box<dyn Error>> {
        static COUNTER: AtomicU64 = AtomicU64::new(0);
        let id = COUNTER.fetch_add(1, Ordering::Relaxed);
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |d| d.as_nanos());
        let dir =
            std::env::temp_dir().join(format!("{prefix}_{}_{}_{}", std::process::id(), nanos, id));
        fs::create_dir_all(&dir)?;
        Ok(Self(dir))
    }

    fn path(&self) -> &Path {
        &self.0
    }
}

impl Drop for TempDirGuard {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn ev(val: Value) -> Result<LiveEvent, Box<dyn Error>> {
    Ok(serde_json::from_value(val)?)
}

fn spec_ev(sym: &str, ts_ns: i64) -> Result<LiveEvent, Box<dyn Error>> {
    let (tick, step, min_qty) = if sym == "BTCUSDT" {
        (10_000_000, 100_000, 100_000)
    } else {
        (100_000, 10_000_000, 10_000_000)
    };
    ev(json!({
        "type": "Spec",
        "recv_ns": ts_ns,
        "exch_ns": ts_ns,
        "symbol": sym,
        "tick_size_e8": tick,
        "qty_step_e8": step,
        "min_order_qty_e8": min_qty,
        "min_notional_e8": 5 * E8,
        "funding_interval_mins": 480
    }))
}

fn oracle_bbo_ev(
    sym: &str,
    ts_ns: i64,
    bid: i64,
    ask: i64,
    qty: i64,
) -> Result<LiveEvent, Box<dyn Error>> {
    ev(json!({
        "type": "OracleBbo",
        "recv_ns": ts_ns,
        "exch_ns": ts_ns,
        "symbol": sym,
        "bid_e8": bid,
        "ask_e8": ask,
        "bid_qty_e8": qty,
        "ask_qty_e8": qty
    }))
}

fn oracle_trade_ev(
    sym: &str,
    ts_ns: i64,
    side: &str,
    px: i64,
    qty: i64,
) -> Result<LiveEvent, Box<dyn Error>> {
    ev(json!({
        "type": "OracleTrade",
        "recv_ns": ts_ns,
        "exch_ns": ts_ns,
        "symbol": sym,
        "side": side,
        "price_e8": px,
        "qty_e8": qty
    }))
}

fn book_l2_ev(
    sym: &str,
    ts_ns: i64,
    bid: i64,
    bid_q: i64,
    ask: i64,
    ask_q: i64,
) -> Result<LiveEvent, Box<dyn Error>> {
    ev(json!({
        "type": "BookL2",
        "recv_ns": ts_ns,
        "exch_ns": ts_ns,
        "symbol": sym,
        "bids": [[bid, bid_q]],
        "asks": [[ask, ask_q]]
    }))
}

fn trade_ev(
    sym: &str,
    ts_ns: i64,
    side: &str,
    px: i64,
    qty: i64,
) -> Result<LiveEvent, Box<dyn Error>> {
    ev(json!({
        "type": "Trade",
        "recv_ns": ts_ns,
        "exch_ns": ts_ns,
        "symbol": sym,
        "side": side,
        "price_e8": px,
        "qty_e8": qty
    }))
}

fn open_flow_events(sym: &str, px: i64, t0: i64) -> Result<Vec<LiveEvent>, Box<dyn Error>> {
    let tk = 100_000_i64;
    let q0 = 1_000 * E8;
    let q1 = 5_000 * E8;
    let jmp = px / 500;
    let obump = px / 250;
    Ok(vec![
        oracle_bbo_ev(sym, t0, px, px + tk, q0)?,
        book_l2_ev(sym, t0, px, q0, px + tk, q0)?,
        book_l2_ev(sym, t0 + 1_000_000_000, px + jmp, q0, px + jmp + tk, q0)?,
        book_l2_ev(sym, t0 + 2_000_000_000, px, q0, px + tk, q0)?,
        oracle_bbo_ev(sym, t0 + 2_000_000_000, px, px + tk, q0)?,
        oracle_bbo_ev(sym, t0 + 4_005_000_000, px + obump, px + obump + tk, q0)?,
        oracle_trade_ev(sym, t0 + 4_010_000_000, "Long", px + obump, 500 * E8)?,
        book_l2_ev(sym, t0 + 4_020_000_000, px, q1, px + tk, E8)?,
        trade_ev(sym, t0 + 4_030_000_000, "Short", px, q1 + q0)?,
        oracle_bbo_ev(sym, t0 + 4_040_000_000, px, px + tk, q0)?,
        book_l2_ev(sym, t0 + 4_050_000_000, px, q0, px + tk, q0)?,
    ])
}

fn read_json(path: &Path) -> Result<Value, Box<dyn Error>> {
    Ok(serde_json::from_str(&fs::read_to_string(path)?)?)
}

fn tmp_sibling(path: &Path) -> PathBuf {
    let mut os = path.as_os_str().to_os_string();
    os.push(".tmp");
    PathBuf::from(os)
}

fn write_cmd_atomic(dir: &Path, name: &str, payload: &Value) -> Result<(), Box<dyn Error>> {
    fs::create_dir_all(dir)?;
    let dst = dir.join(name);
    let tmp = dir.join(format!(".{name}.tmp"));
    fs::write(&tmp, serde_json::to_vec(payload)?)?;
    fs::rename(&tmp, &dst)?;
    Ok(())
}

fn assert_all_portfolios_parity(val: &Value) -> Result<&Vec<Value>, Box<dyn Error>> {
    let ports = val["portfolios"]
        .as_array()
        .ok_or("portfolios must be an array")?;
    assert_eq!(ports.len(), 64);
    for p in ports {
        let op = p["op_wallet_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("op_wallet_e8")?;
        let upnl = p["upnl_e8"].as_i64().map(i128::from).ok_or("upnl_e8")?;
        let vl = p["vault_locked_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("vault_locked_e8")?;
        let mr = p["manual_reserve_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("manual_reserve_e8")?;
        let eq = p["e_total_mtm_e8"]
            .as_i64()
            .map(i128::from)
            .ok_or("e_total_mtm_e8")?;
        let drift = p["max_abs_drift_e8"].as_i64().ok_or("max_abs_drift_e8")?;
        let w_op = p["w_op_e8"].as_i64().ok_or("w_op_e8")?;
        assert_eq!(eq, op + upnl + vl + mr);
        assert_eq!(drift, 0);
        assert!(w_op > 0);
    }
    Ok(ports)
}

fn find_port<'a>(ports: &'a [Value], arm: &str, tier: &str) -> Result<&'a Value, Box<dyn Error>> {
    ports
        .iter()
        .find(|p| p["arm"] == arm && p["tier"] == tier)
        .ok_or_else(|| format!("missing portfolio {arm}/{tier}").into())
}

#[test]
fn live_matrix_atomic_1hz_write_and_exact_i128_e8_parity() -> Result<(), Box<dyn Error>> {
    let tmp = TempDirGuard::new("va43f_atomic")?;
    let nested_path = tmp
        .path()
        .join("nested")
        .join("sub")
        .join("live_matrix.json");

    let mut runner = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    runner.enable_live_matrix(&nested_path, 1)?;

    for e in [
        spec_ev("BTCUSDT", 1)?,
        spec_ev("SOLUSDT", 2)?,
        oracle_bbo_ev("BTCUSDT", 500_000_000, 50_000 * E8, 50_001 * E8, E8)?,
        book_l2_ev("BTCUSDT", 500_000_000, 50_000 * E8, E8, 50_001 * E8, E8)?,
        oracle_bbo_ev(
            "SOLUSDT",
            500_000_000,
            100 * E8,
            100 * E8 + 100_000,
            100 * E8,
        )?,
        book_l2_ev(
            "SOLUSDT",
            500_000_000,
            100 * E8,
            100 * E8,
            100 * E8 + 100_000,
            100 * E8,
        )?,
        trade_ev(
            "SOLUSDT",
            1_200_000_000,
            "Long",
            100 * E8 + 100_000,
            10 * E8,
        )?,
        book_l2_ev(
            "SOLUSDT",
            2_000_000_000,
            100 * E8 + 200_000,
            100 * E8,
            100 * E8 + 300_000,
            100 * E8,
        )?,
    ] {
        runner.process_event(&e)?;
    }

    assert!(nested_path.is_file());
    assert!(!tmp_sibling(&nested_path).exists());

    let val = read_json(&nested_path)?;
    assert_eq!(val["schema_version"], 1);
    assert_eq!(val["status"], "RUNNING");
    assert_eq!(val["m_cum_ref"], 344);
    assert_eq!(val["global_max_abs_drift_e8"], 0);
    assert_eq!(val["pulse_seq"], 0);
    assert!(val["live_seq"].as_u64().unwrap_or(0) >= 1);
    assert_all_portfolios_parity(&val)?;
    Ok(())
}

#[test]
fn live_matrix_updates_upnl_every_1s_between_60s_pulses_without_touching_vault(
) -> Result<(), Box<dyn Error>> {
    let tmp = TempDirGuard::new("va43f_1hz_upnl")?;
    let vault_dir = tmp.path().join("vault");
    let live_path = tmp.path().join("live_matrix.json");

    let mut runner = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    runner.enable_vaults_with_options(&vault_dir, false)?;
    runner.enable_live_matrix(&live_path, 1)?;

    let mut init = vec![
        spec_ev("BTCUSDT", 1)?,
        spec_ev("SOLUSDT", 2)?,
        oracle_bbo_ev("BTCUSDT", 500_000_000, 50_000 * E8, 50_001 * E8, E8)?,
        book_l2_ev("BTCUSDT", 500_000_000, 50_000 * E8, E8, 50_001 * E8, E8)?,
    ];
    init.extend(open_flow_events("SOLUSDT", 100 * E8, 1_000_000_000)?);
    for e in &init {
        assert!(runner.process_event(e)?.is_none());
    }

    let mut prev_seq = 0_u64;
    let mut prev_upnl = i64::MIN;
    let mut prev_eq = i64::MIN;
    for (idx, sec) in [7_i64, 8, 9, 10].into_iter().enumerate() {
        let delta = (idx as i64 + 1) * 1_000_000;
        let tick = book_l2_ev(
            "SOLUSDT",
            sec * 1_000_000_000,
            100 * E8 + delta,
            100 * E8,
            100 * E8 + delta + 100_000,
            100 * E8,
        )?;
        assert!(runner.process_event(&tick)?.is_none());
        let val = read_json(&live_path)?;
        let seq = val["live_seq"].as_u64().ok_or("live_seq")?;
        assert!(seq > prev_seq);
        assert_eq!(val["pulse_seq"], 0);
        assert_eq!(val["status"], "RUNNING");
        assert_eq!(val["global_max_abs_drift_e8"], 0);
        let ports = assert_all_portfolios_parity(&val)?;
        let p = find_port(ports, "M3CycleV2", "Tier100")?;
        assert_eq!(p["active_slots"], 1);
        let upnl = p["upnl_e8"].as_i64().ok_or("upnl_e8")?;
        let eq = p["e_total_mtm_e8"].as_i64().ok_or("e_total_mtm_e8")?;
        assert!(upnl > prev_upnl);
        assert!(eq > prev_eq);
        prev_seq = seq;
        prev_upnl = upnl;
        prev_eq = eq;
    }

    assert_eq!(fs::metadata(vault_dir.join("market_1m.jsonl"))?.len(), 0);
    assert_eq!(
        fs::metadata(vault_dir.join("M3_CycleV2").join("regime_1m.jsonl"))?.len(),
        0
    );
    assert!(!vault_dir.join("live_matrix.json").exists());
    Ok(())
}

#[test]
fn live_matrix_flushes_immediately_on_manual_position_close_and_cycle_flush(
) -> Result<(), Box<dyn Error>> {
    let tmp = TempDirGuard::new("va43f_manual_flush")?;
    let vault_dir = tmp.path().join("vault");
    let cmd_dir = tmp.path().join("manual_cmds");
    let live_path = tmp.path().join("live_matrix.json");

    let mut runner = AblationRunner::with_tiers(0.0, 60, &CapitalTier::ALL);
    runner.enable_vaults_with_options(&vault_dir, false)?;
    runner.enable_manual_cmd_dir(&cmd_dir)?;
    runner.enable_live_matrix(&live_path, 60)?;

    let mut init = vec![
        spec_ev("BTCUSDT", 1)?,
        spec_ev("SOLUSDT", 2)?,
        spec_ev("AAVEUSDT", 3)?,
        oracle_bbo_ev("BTCUSDT", 500_000_000, 50_000 * E8, 50_001 * E8, E8)?,
        book_l2_ev("BTCUSDT", 500_000_000, 50_000 * E8, E8, 50_001 * E8, E8)?,
    ];
    init.extend(open_flow_events("SOLUSDT", 100 * E8, 1_000_000_000)?);
    init.extend(open_flow_events("AAVEUSDT", 100 * E8, 10_000_000_000)?);
    init.push(book_l2_ev(
        "SOLUSDT",
        16_000_000_000,
        101 * E8,
        100 * E8,
        101 * E8 + 100_000,
        100 * E8,
    )?);
    for e in &init {
        assert!(runner.process_event(e)?.is_none());
    }
    assert!(!live_path.exists());

    write_cmd_atomic(
        &cmd_dir,
        "101.json",
        &json!({
            "cmd_id": "101",
            "action": "ManualPositionClose",
            "arm": "M4Manual",
            "tier": "Tier200",
            "symbol": "SOLUSDT",
            "side": "Long"
        }),
    )?;
    let tick1 = book_l2_ev("BTCUSDT", 17_000_000_000, 50_000 * E8, E8, 50_001 * E8, E8)?;
    assert!(runner.process_event(&tick1)?.is_none());
    assert!(live_path.is_file());

    let val1 = read_json(&live_path)?;
    let seq1 = val1["live_seq"].as_u64().ok_or("live_seq")?;
    assert!(seq1 >= 1);
    assert_eq!(val1["pulse_seq"], 0);
    assert_eq!(val1["status"], "RUNNING");
    assert_eq!(val1["global_max_abs_drift_e8"], 0);
    let ports1 = assert_all_portfolios_parity(&val1)?;
    let m4_1 = find_port(ports1, "M4Manual", "Tier200")?;
    assert_eq!(m4_1["active_slots"], 1);
    assert!(m4_1["trades_closed"].as_u64().unwrap_or(0) >= 1);
    assert_eq!(m4_1["max_abs_drift_e8"], 0);

    write_cmd_atomic(
        &cmd_dir,
        "102.json",
        &json!({
            "cmd_id": "102",
            "action": "ManualCycleFlush",
            "arm": "M4Manual",
            "tier": "Tier200"
        }),
    )?;
    let tick2 = book_l2_ev("BTCUSDT", 19_000_000_000, 50_000 * E8, E8, 50_001 * E8, E8)?;
    assert!(runner.process_event(&tick2)?.is_none());

    let val2 = read_json(&live_path)?;
    let seq2 = val2["live_seq"].as_u64().ok_or("live_seq")?;
    assert!(seq2 > seq1);
    assert_eq!(val2["pulse_seq"], 0);
    assert_eq!(val2["global_max_abs_drift_e8"], 0);
    let ports2 = assert_all_portfolios_parity(&val2)?;
    let m4_2 = find_port(ports2, "M4Manual", "Tier200")?;
    assert_eq!(m4_2["active_slots"], 0);
    assert_eq!(m4_2["cycle_flush"]["cycles_completed"], 1);
    assert_eq!(m4_2["max_abs_drift_e8"], 0);
    Ok(())
}

#[test]
fn cli_paper_live_matrix_flags_optional_and_rejects_zero_secs() -> Result<(), Box<dyn Error>> {
    let tmp = TempDirGuard::new("va43f_cli")?;
    let tape = tmp.path().join("mini.ndjson");
    let lines = [
        json!({"type":"Spec","recv_ns":1,"exch_ns":1,"symbol":"BTCUSDT","tick_size_e8":10_000_000,"qty_step_e8":100_000,"min_order_qty_e8":100_000,"min_notional_e8":5*E8,"funding_interval_mins":480}),
        json!({"type":"Spec","recv_ns":2,"exch_ns":2,"symbol":"SOLUSDT","tick_size_e8":100_000,"qty_step_e8":10_000_000,"min_order_qty_e8":10_000_000,"min_notional_e8":5*E8,"funding_interval_mins":480}),
        json!({"type":"OracleBbo","recv_ns":1_000_000_000,"exch_ns":1_000_000_000,"symbol":"BTCUSDT","bid_e8":50_000*E8,"ask_e8":50_001*E8,"bid_qty_e8":E8,"ask_qty_e8":E8}),
        json!({"type":"BookL2","recv_ns":2_000_000_000,"exch_ns":2_000_000_000,"symbol":"SOLUSDT","bids":[[100*E8,10*E8]],"asks":[[100*E8+100_000,10*E8]]}),
    ]
    .into_iter()
    .map(|v| serde_json::to_string(&v))
    .collect::<Result<Vec<_>, _>>()?
    .join("\n")
        + "\n";
    fs::write(&tape, lines)?;

    let case1 = tmp.path().join("case1");
    fs::create_dir_all(&case1)?;
    let out1 = case1.join("out.jsonl");
    let sum1 = case1.join("summary.json");
    let args1 = vec![
        "--input".into(),
        tape.display().to_string(),
        "--out-jsonl".into(),
        out1.display().to_string(),
        "--summary-json".into(),
        sum1.display().to_string(),
        "--pulse-secs".into(),
        "60".into(),
    ];
    assert!(run_paper_live_ablation(&args1).is_ok());
    let mut entries1: Vec<String> = fs::read_dir(&case1)?
        .filter_map(Result::ok)
        .filter_map(|e| e.file_name().into_string().ok())
        .collect();
    entries1.sort();
    assert_eq!(
        entries1,
        vec!["out.jsonl".to_string(), "summary.json".to_string()]
    );

    let case2 = tmp.path().join("case2");
    let args2 = vec![
        "--input".into(),
        tape.display().to_string(),
        "--out-jsonl".into(),
        case2.join("out.jsonl").display().to_string(),
        "--summary-json".into(),
        case2.join("summary.json").display().to_string(),
        "--live-matrix-secs".into(),
        "0".into(),
    ];
    assert!(matches!(
        run_paper_live_ablation(&args2),
        Err(DomainError::Cli(_))
    ));

    let case3 = tmp.path().join("case3");
    let live3 = case3.join("live_matrix.json");
    let args3 = vec![
        "--input".into(),
        tape.display().to_string(),
        "--out-jsonl".into(),
        case3.join("out.jsonl").display().to_string(),
        "--summary-json".into(),
        case3.join("summary.json").display().to_string(),
        "--live-matrix-path".into(),
        live3.display().to_string(),
        "--live-matrix-secs".into(),
        "1".into(),
        "--pulse-secs".into(),
        "60".into(),
    ];
    assert!(run_paper_live_ablation(&args3).is_ok());
    assert!(live3.is_file());
    assert!(!tmp_sibling(&live3).exists());

    let val3 = read_json(&live3)?;
    assert_eq!(val3["status"], "FINAL_SUMMARY");
    assert_eq!(val3["global_max_abs_drift_e8"], 0);
    assert_all_portfolios_parity(&val3)?;
    Ok(())
}
