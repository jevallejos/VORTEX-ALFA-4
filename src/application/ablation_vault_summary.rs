use std::collections::BTreeMap;
use std::path::Path;

use serde::{Deserialize, Serialize};

use crate::application::{
    ablation_forensics::SpecRegistry, ablation_hooks::ClosedTradeBundle, ablation_metrics::*,
    ablation_policy::*, ablation_telemetry::*, ablation_vault::AblationVaultHub,
    ablation_vault_types::*,
};
use crate::domain::arms::{universes::build_mask_for_list, universes::ORACLE_SYMBOL, ArmPolicy};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_signals::SignalEngine;
use crate::domain::signals::ablation_types::*;
use crate::domain::treasury::TreasurySnapshot;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct TierFillRatioCurve {
    pub tier: CapitalTier,
    pub trades: u64,
    pub mean_fill_ratio: f64,
    pub p10_fill_ratio: f64,
    pub p50_fill_ratio: f64,
    pub p90_fill_ratio: f64,
    pub stub_fills_lt_15pct: u64,
    pub full_fills_ge_99pct: u64,
}

impl TierFillRatioCurve {
    pub fn from_acc(tier: CapitalTier, a: &FillRatioAccum) -> Self {
        Self {
            tier,
            trades: a.trades,
            mean_fill_ratio: a.mean(),
            p10_fill_ratio: a.quantiles.quantile(0.10),
            p50_fill_ratio: a.quantiles.quantile(0.50),
            p90_fill_ratio: a.quantiles.quantile(0.90),
            stub_fills_lt_15pct: a.stub_fills_lt_15pct,
            full_fills_ge_99pct: a.full_fills_ge_99pct,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct SymbolArmBreakdown {
    pub symbol: String,
    pub trades: u64,
    pub wins: u64,
    pub losses: u64,
    pub gross_e8: i128,
    pub fees_e8: i128,
    pub funding_e8: i128,
    pub net_e8: i128,
    pub stub_fills: u64,
    pub mean_fill_ratio: f64,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct VaultTreasuryTierSummary {
    pub tier: CapitalTier,
    pub sinking_fund_e8: i128,
    pub vault_pending_e8: i128,
    pub vault_locked_e8: i128,
    pub compound_e8: i128,
    pub deficit_e8: i128,
    pub effective_clip_e8: i128,
    pub treasury_phase: String,
    pub sweeps_count: u64,
    pub prunes_anti_stub: u64,
    pub prunes_breakeven_decay: u64,
    pub prunes_emergency: u64,
}

impl VaultTreasuryTierSummary {
    pub fn from_snap(tier: CapitalTier, tr: Option<TreasurySnapshot>, prunes: [u64; 3]) -> Self {
        let t = tr.as_ref();
        Self {
            tier,
            sinking_fund_e8: t.map_or(0, |x| x.sinking_fund_e8),
            vault_pending_e8: t.map_or(0, |x| x.vault_pending_e8),
            vault_locked_e8: t.map_or(0, |x| x.vault_locked_e8),
            compound_e8: t.map_or(0, |x| x.compound_e8),
            deficit_e8: t.map_or(0, |x| x.deficit_e8),
            effective_clip_e8: t.map_or_else(|| tier.target_clip_e8(), |x| x.effective_clip_e8),
            treasury_phase: t.map_or_else(|| "None".to_string(), |x| x.phase.as_str().to_string()),
            sweeps_count: t.map_or(0, |x| x.sweeps_count),
            prunes_anti_stub: prunes[0],
            prunes_breakeven_decay: prunes[1],
            prunes_emergency: prunes[2],
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultArmSummary {
    pub run_id: String,
    pub arm: ArmId,
    pub vault_dir: String,
    pub max_abs_drift_e8: i128,
    pub trades_closed: u64,
    pub realized_net_e8: i128,
    pub fees_e8: i128,
    pub funding_e8: i128,
    pub tiers: Vec<ArmMetricsSnapshot>,
    #[serde(default)]
    pub treasury_tiers: Vec<VaultTreasuryTierSummary>,
    pub fill_ratio_curve: Vec<TierFillRatioCurve>,
    pub by_symbol: Vec<SymbolArmBreakdown>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultLatestState {
    pub run_id: String,
    pub pulse_seq: u64,
    pub ts_ns: i64,
    pub events_processed: u64,
    pub global_max_abs_drift_e8: i128,
    pub snapshots: Vec<ArmMetricsSnapshot>,
    pub open_positions: Vec<OpenPositionView>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct VaultSummaryAll {
    pub run_id: String,
    pub global_max_abs_drift_e8: i128,
    pub arm_vaults: Vec<VaultArmSummary>,
    pub summary: AblationSummary,
}

pub(crate) fn collect_treasury_snaps(
    arms: &[ArmRuntime],
) -> BTreeMap<(ArmId, CapitalTier), TreasurySnapshot> {
    arms.iter()
        .filter_map(|a| {
            a.ledger
                .treasury_snapshot()
                .map(|s| ((a.ledger.arm, a.ledger.tier), s))
        })
        .collect()
}

pub(crate) fn build_arm_summary(
    meta: (String, ArmId, &'static str),
    sp: &[ArmMetricsSnapshot],
    tier_fills: &BTreeMap<CapitalTier, FillRatioAccum>,
    by_sym: &BTreeMap<String, SymbolTradeAccum>,
    tr_snaps: &BTreeMap<(ArmId, CapitalTier), TreasurySnapshot>,
    tier_prunes: &BTreeMap<CapitalTier, [u64; 3]>,
) -> VaultArmSummary {
    let (run_id, arm, dname) = meta;
    let def = FillRatioAccum::default();
    let ts: Vec<_> = sp.iter().filter(|p| p.arm == arm).cloned().collect();
    let fc = TierFillRatioCurve::from_acc;
    let get = |t| tier_fills.get(&t).unwrap_or(&def);
    let fill_ratio_curve = if ts.is_empty() {
        tier_fills.iter().map(|(&t, st)| fc(t, st)).collect()
    } else {
        ts.iter().map(|s| fc(s.tier, get(s.tier))).collect()
    };
    let treasury_tiers = ts
        .iter()
        .map(|s| {
            let pr = tier_prunes.get(&s.tier).copied().unwrap_or([0; 3]);
            VaultTreasuryTierSummary::from_snap(s.tier, tr_snaps.get(&(arm, s.tier)).copied(), pr)
        })
        .collect();
    let by_symbol = by_sym
        .iter()
        .map(|(s, a)| SymbolArmBreakdown {
            symbol: s.clone(),
            trades: a.trades,
            wins: a.wins,
            losses: a.losses,
            gross_e8: a.gross_e8,
            fees_e8: a.fees_e8,
            funding_e8: a.funding_e8,
            net_e8: a.net_e8,
            stub_fills: a.stub_fills,
            mean_fill_ratio: a.mean_fill_ratio(),
        })
        .collect();
    VaultArmSummary {
        run_id,
        arm,
        vault_dir: dname.to_string(),
        max_abs_drift_e8: ts.iter().map(|t| t.max_abs_drift_e8).max().unwrap_or(0),
        trades_closed: ts.iter().map(|t| t.trades_closed).sum(),
        realized_net_e8: ts.iter().map(|t| t.realized_net_e8).sum(),
        fees_e8: ts.iter().map(|t| t.fees_e8).sum(),
        funding_e8: ts.iter().map(|t| t.funding_e8).sum(),
        tiers: ts,
        treasury_tiers,
        fill_ratio_curve,
        by_symbol,
    }
}

pub(crate) fn build_pulse_from_arms(
    arms: &[ArmRuntime],
    books: &BboMap,
    specs: &SpecMap,
    sig_eng: &SignalEngine,
    r_ev: (i64, u64),
) -> Result<AblationPulse, DomainError> {
    let mut snapshots = Vec::with_capacity(arms.len());
    let mut open_positions = Vec::new();
    for a in arms {
        snapshots.push(a.snapshot(books, None)?);
        let env = (books, specs, sig_eng, r_ev.0);
        open_positions.extend(build_open_positions(
            &a.ledger,
            &a.fifo,
            &a.green_tp,
            a.policy,
            env,
        )?);
    }
    Ok(AblationPulse {
        ts_ns: r_ev.0,
        events_processed: r_ev.1,
        snapshots,
        open_positions,
    })
}

pub(crate) fn build_symbol_regimes(
    mask: crate::domain::arms::SymbolMask,
    spec_syms: &[String],
    sig_eng: &SignalEngine,
    bin_spread_bps: &BTreeMap<String, f64>,
) -> Vec<VaultSymbolRegime> {
    let fin = |v: f64| [0.0, v][usize::from(v.is_finite())];
    let mut out = Vec::new();
    for (si, sym) in spec_syms.iter().enumerate() {
        if mask.contains(si) && sym.as_str() != ORACLE_SYMBOL {
            let st = sig_eng.symbol_state(sym);
            out.push(VaultSymbolRegime {
                symbol: sym.clone(),
                spread_bps: fin(st.map_or(0.0, |s| s.spread_bps())),
                sigma_60s_bps: fin(st.map_or(0.0, |s| s.sigma_60s_bps())),
                spread_bin_bps: fin(bin_spread_bps.get(sym.as_str()).copied().unwrap_or(0.0)),
            });
        }
    }
    out
}

pub(crate) fn build_liq_event(
    tid: u64,
    bundle: &ClosedTradeBundle,
    liq_mark_px: Option<i64>,
) -> VaultEventRecord {
    let (r, f) = (&bundle.record, &bundle.forensics);
    let m = InstrumentSpecE8::notional_e8(r.entry_px_e8, r.qty_e8) / LEVERAGE_X;
    let clamp = |v: i128| v.clamp(i128::from(i64::MIN), i128::from(i64::MAX)) as i64;
    VaultEventRecord::Liquidation {
        ts_ns: f.close_ts_ns,
        arm: r.arm,
        tier: r.tier,
        symbol: r.symbol.clone(),
        side: r.side,
        qty_e8: r.qty_e8,
        entry_px_e8: r.entry_px_e8,
        mark_px_e8: liq_mark_px.unwrap_or(r.exit_px_e8),
        margin_lost_e8: clamp(m),
        net_e8: clamp(r.net_e8),
        trade_id: tid,
    }
}

pub(crate) fn sweep_arm_and_log(
    vaults: Option<&mut AblationVaultHub>,
    arm: &mut ArmRuntime,
    arm_idx: usize,
    books: &BboMap,
    ts_ns: i64,
) -> Result<(), DomainError> {
    if let Some(sw) = arm.ledger.try_sweep_vault(books, ts_ns)? {
        if let Some(v) = vaults {
            v.on_vault_sweep(arm_idx, arm.ledger.tier, &sw)?;
        }
    }
    Ok(())
}

pub(crate) fn dispatch_entry_signal(
    arms: &mut [ArmRuntime],
    sig: Option<EntrySignal>,
    sym_idx: Option<usize>,
    specs: &SpecMap,
    bin_spread: &BTreeMap<String, f64>,
    ts: Ts,
) {
    if let (Some(sig), Some(si)) = (sig, sym_idx) {
        if let Some(sp) = specs.get(&sig.symbol) {
            let bsp = bin_spread.get(&sig.symbol).copied().unwrap_or(0.0);
            for arm in arms {
                arm.try_entry_signal(si, &sig, sp, ts, bsp);
            }
        }
    }
}

pub(crate) fn sync_spec_masks(
    ev: &LiveEvent,
    specs: &SpecMap,
    reg: &mut SpecRegistry,
    arms: &mut [ArmRuntime],
    vaults: Option<&mut AblationVaultHub>,
    policies: &[&'static dyn ArmPolicy],
) {
    if let LiveEvent::Spec { symbol, .. } = ev {
        if let Some(sp) = specs.get(symbol) {
            reg.register(sp);
            for a in arms {
                a.active_mask = build_mask_for_list(reg.specs(), a.policy.allowed_symbols());
            }
            if let Some(v) = vaults {
                v.sync_masks(reg.specs(), reg.symbols(), policies);
            }
        }
    }
}

pub(crate) fn write_latest_state(
    root_dir: &Path,
    run_id: String,
    seq_ts: (u64, i64),
    ev_dr: (u64, i128),
    s: &[ArmMetricsSnapshot],
    o: &[OpenPositionView],
) -> Result<(), DomainError> {
    let st = VaultLatestState {
        run_id,
        pulse_seq: seq_ts.0,
        ts_ns: seq_ts.1,
        events_processed: ev_dr.0,
        global_max_abs_drift_e8: ev_dr.1,
        snapshots: s.to_vec(),
        open_positions: o.to_vec(),
    };
    write_json_pretty_atomic(&root_dir.join("latest_state.json"), &st)
}
