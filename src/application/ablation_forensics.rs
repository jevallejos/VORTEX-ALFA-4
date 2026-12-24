use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

pub use crate::application::ablation_pruning_state::{
    PositionPruneState, PruneEvent, PruneRule, PruningTracker,
};
use crate::application::ablation_telemetry::{ClosedTradeRecord, LedgerClose};
use crate::domain::signals::ablation_types::*;
use crate::domain::treasury::TreasurySnapshot;
use ExitReason::IsolatedLiquidation;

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

#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct EntryMicroContext {
    pub score_3f: f64,
    pub u_bin_bps: f64,
    pub spread_bin_bps: f64,
    pub spread_byb_bps: f64,
    pub sigma_60s_bps: f64,
    pub tick_bps: f64,
    pub imbalance_nl_ns: i64,
    pub open_slots_before: usize,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct ClosedTradeForensics {
    pub signal_ts_ns: i64,
    pub order_sent_ts_ns: i64,
    pub first_fill_ts_ns: i64,
    pub last_fill_ts_ns: i64,
    pub tp_placed_ts_ns: Option<i64>,
    pub close_ts_ns: i64,
    pub hold_ns: i64,
    pub dual_clock_gap_ns: i64,
    pub micro: EntryMicroContext,
    pub target_notional_e8: i128,
    pub filled_notional_e8: i128,
    pub fill_ratio: f64,
    pub partial_fills_count: u32,
    pub is_stub_fill: bool,
    pub mfe_bps: f64,
    pub mae_bps: f64,
    pub min_dist_liq_pct: f64,
    pub fee_in_e8: i128,
    pub fee_out_e8: i128,
    pub funding_cuts_count: u32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ClosedTradeBundle {
    pub record: ClosedTradeRecord,
    pub forensics: ClosedTradeForensics,
    #[serde(default)]
    pub treasury: Option<TreasurySnapshot>,
    #[serde(default)]
    pub prune_rule: PruneRule,
    #[serde(default)]
    pub vault_locked_e8: i128,
    #[serde(default)]
    pub compound_e8: i128,
    #[serde(default)]
    pub effective_clip_e8: i128,
    #[serde(default)]
    pub open_trade_id: u64,
}

#[derive(Copy, Clone, Debug, Default)]
struct PendingEntryMeta(i64, i128, EntryMicroContext);
#[derive(Copy, Clone, Debug)]
struct PositionForensicMeta(ClosedTradeForensics, u64);

#[derive(Clone, Debug, Default)]
pub struct ForensicTracker {
    pending_entry: BTreeMap<String, PendingEntryMeta>,
    open_meta: BTreeMap<String, PositionForensicMeta>,
}

fn dlp(r: f64) -> f64 {
    ((r - LIQUIDATION_ADVERSE_BPS) / 100.0).max(0.0)
}
fn mk_meta(p: PendingEntryMeta, ts: i64, open_id: u64) -> PositionForensicMeta {
    PositionForensicMeta(
        ClosedTradeForensics {
            signal_ts_ns: p.0,
            order_sent_ts_ns: p.0,
            first_fill_ts_ns: ts,
            last_fill_ts_ns: ts,
            micro: p.2,
            target_notional_e8: p.1,
            partial_fills_count: 1,
            min_dist_liq_pct: LIQUIDATION_ADVERSE_BPS.abs() / 100.0,
            ..Default::default()
        },
        open_id,
    )
}

impl ForensicTracker {
    pub fn record_entry_micro(
        &mut self,
        s: &EntrySignal,
        sp: &InstrumentSpecE8,
        sb: f64,
        meta: (i64, usize, i64, i128),
    ) {
        let micro = build_entry_micro_context(s, sp, sb, meta.0, meta.1);
        self.record_entry_sent(&s.symbol, meta.2, meta.3, micro);
    }
    pub fn record_entry_sent(&mut self, s: &str, ts: i64, tgt: i128, m: EntryMicroContext) {
        self.pending_entry
            .insert(s.to_owned(), PendingEntryMeta(ts, tgt, m));
    }
    pub fn on_entry_fill(&mut self, sym: &str, fill_ts_ns: i64, is_first_fill: bool, open_id: u64) {
        if is_first_fill || !self.open_meta.contains_key(sym) {
            let d = PendingEntryMeta(fill_ts_ns, 0, Default::default());
            let m = mk_meta(
                self.pending_entry.remove(sym).unwrap_or(d),
                fill_ts_ns,
                open_id,
            );
            self.open_meta.insert(sym.to_owned(), m);
        } else if let Some(m) = self.open_meta.get_mut(sym) {
            let n = m.0.partial_fills_count.saturating_add(1);
            (m.0.partial_fills_count, m.0.last_fill_ts_ns) = (n, fill_ts_ns);
        }
    }
    #[must_use]
    pub fn open_trade_id(&self, sym: &str) -> u64 {
        self.open_meta.get(sym).map_or(0, |m| m.1)
    }
    pub fn on_tp_placed(&mut self, sym: &str, ts_ns: i64) {
        if let Some(m) = self.open_meta.get_mut(sym) {
            m.0.tp_placed_ts_ns.get_or_insert(ts_ns);
        }
    }
    pub fn on_funding_cut(&mut self, sym: &str) {
        if let Some(m) = self.open_meta.get_mut(sym) {
            m.0.funding_cuts_count = m.0.funding_cuts_count.saturating_add(1);
        }
    }
    pub fn on_price_ret(&mut self, sym: &str, ret_bps: f64) {
        if let Some(m) = self.open_meta.get_mut(sym).filter(|_| ret_bps.is_finite()) {
            m.0.min_dist_liq_pct = m.0.min_dist_liq_pct.min(dlp(ret_bps));
        }
    }
    #[must_use]
    pub fn target_notional_e8(&self, sym: &str) -> i128 {
        self.open_meta
            .get(sym)
            .map_or(0, |m| m.0.target_notional_e8)
    }
    pub fn finalize_close(
        &mut self,
        rec: &LedgerClose,
        treasury: Option<TreasurySnapshot>,
        prune_rule: PruneRule,
    ) -> ClosedTradeBundle {
        let (ct, rq) = (rec.record.ts_ns, &rec.record);
        let h =
            (rec.hold_secs.max(0.0) * 1e9).round() as i64 * i64::from(rec.hold_secs.is_finite());
        let s = ct.saturating_sub(h);
        let fb = || mk_meta(PendingEntryMeta(s, 0, Default::default()), s, 0);
        let PositionForensicMeta(mut f, open_trade_id) =
            self.open_meta.remove(&rq.symbol).unwrap_or_else(fb);
        let fn_e8 = InstrumentSpecE8::notional_e8(rq.entry_px_e8, rq.qty_e8);
        let t = f.target_notional_e8;
        let g0 = f.tp_placed_ts_ns.unwrap_or(f.last_fill_ts_ns);
        let r = [0.0, (fn_e8 as f64 / t.max(1) as f64).clamp(0.0, 1.0)][usize::from(t > 0)];
        (f.close_ts_ns, f.hold_ns) = (ct, ct.saturating_sub(f.first_fill_ts_ns).max(0));
        (f.dual_clock_gap_ns, f.filled_notional_e8) = (ct.saturating_sub(g0).max(0), fn_e8);
        (f.fill_ratio, f.is_stub_fill) = (r, r < 0.15);
        (f.mfe_bps, f.mae_bps) = (rec.mfe_bps, rec.mae_bps);
        (f.fee_in_e8, f.fee_out_e8) = (rec.fee_in_e8, rec.fee_out_e8);
        let md = f.min_dist_liq_pct.min(dlp(-rec.mae_bps));
        let dl = [f.min_dist_liq_pct, md][usize::from(rec.mae_bps.is_finite())];
        f.min_dist_liq_pct = [dl, 0.0][usize::from(rec.reason == IsolatedLiquidation)];
        ClosedTradeBundle {
            record: rq.clone(),
            forensics: f,
            treasury,
            prune_rule,
            vault_locked_e8: 0,
            compound_e8: 0,
            effective_clip_e8: 0,
            open_trade_id,
        }
    }
}

pub use crate::application::ablation_forensics_helpers::{
    build_entry_micro_context, compute_entry_order,
};
pub(crate) use crate::application::ablation_forensics_helpers::{
    ingest_runner_event, SpecRegistry,
};
