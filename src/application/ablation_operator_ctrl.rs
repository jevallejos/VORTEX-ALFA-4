use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::application::ablation_manual_parse::RejectMeta;
use crate::application::ablation_manual_reserve::{ManualAckEvent, ManualRejectEvent};
use crate::application::ablation_manual_state::{
    ManualCommandRejectedRecord, ManualCycleController,
};
use crate::application::ablation_policy::ArmRuntime;
use crate::application::ablation_runner::AblationRunner;
use crate::application::ablation_target_cycle::TargetCycleController;
use crate::application::ablation_vault_summary::build_pulse_from_arms;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ArmId, ArmMetricsSnapshot, CapitalTier};

pub const MAX_MANUAL_TARGET_BPS: u32 = 590;

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct CycleGroupTotals {
    #[serde(rename = "M3")]
    pub m3: u64,
    #[serde(rename = "M5")]
    pub m5: u64,
    #[serde(rename = "M4")]
    pub m4: u64,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct CycleTotals {
    pub global: u64,
    pub by_group: CycleGroupTotals,
    pub by_arm: BTreeMap<ArmId, u64>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct LatestStateMeta {
    pub uptime_secs: u64,
    pub unlimited_runtime: bool,
    pub global_drain_mode: bool,
    pub total_open_positions: usize,
    pub cycle_totals: CycleTotals,
}

impl Default for LatestStateMeta {
    fn default() -> Self {
        Self {
            uptime_secs: 0,
            unlimited_runtime: true,
            global_drain_mode: false,
            total_open_positions: 0,
            cycle_totals: compute_cycle_totals(std::iter::empty()),
        }
    }
}

/// Aggregates closed cycle counts across global, M3/M5/M4 groups, and all 16 arms.
#[must_use]
pub fn compute_cycle_totals<I>(items: I) -> CycleTotals
where
    I: IntoIterator<Item = (ArmId, u64)>,
{
    let mut by_arm: BTreeMap<ArmId, u64> = ArmId::ALL.into_iter().map(|a| (a, 0)).collect();
    let (mut by_group, mut global) = (CycleGroupTotals::default(), 0u64);
    for (arm, cyc) in items {
        global = global.saturating_add(cyc);
        if let Some(entry) = by_arm.get_mut(&arm) {
            *entry = (*entry).saturating_add(cyc);
        }
        match arm {
            ArmId::M3Ref
            | ArmId::M3CycleV2
            | ArmId::M3TargetV3
            | ArmId::M3Target01
            | ArmId::M3Manual => {
                by_group.m3 = by_group.m3.saturating_add(cyc);
            }
            ArmId::M5HeavyRef
            | ArmId::M5HeavyCycleV2
            | ArmId::M5HeavyTargetV3
            | ArmId::M5HeavyTarget01
            | ArmId::M5Manual => by_group.m5 = by_group.m5.saturating_add(cyc),
            _ => by_group.m4 = by_group.m4.saturating_add(cyc),
        }
    }
    CycleTotals {
        global,
        by_group,
        by_arm,
    }
}

/// Computes integer elapsed runtime in seconds with zero artificial day cap.
#[must_use]
pub fn compute_uptime_secs(first_ts_ns: Option<i64>, now_ts_ns: i64) -> u64 {
    first_ts_ns
        .filter(|&f| f > 0 && now_ts_ns > f)
        .map_or(0, |f| {
            u64::try_from(now_ts_ns.saturating_sub(f)).unwrap_or(0) / 1_000_000_000
        })
}

pub(crate) fn sync_manual_to_target(mc: &ManualCycleController, bps: u32) -> TargetCycleController {
    let st = mc.state;
    let mut tc = TargetCycleController::new(st.w0_e8, i64::from(bps), st.cycle_start_ts_ns)
        .with_sweep_to_vault(true);
    tc.state.cycle_start_w_op_e8 = st.cycle_start_w_op_e8;
    tc.state.vault_locked_e8 = st.vault_locked_e8;
    tc.state.liq_debt_e8 = st.liq_debt_e8;
    tc.state.cycle_op_gain_e8 = st.cycle_realized_net_e8;
    tc.state.last_realizable_e8 = st.w0_e8.max(st.cycle_start_w_op_e8);
    tc.state.cycles_completed = st.cycles_completed;
    tc.state.last_flush_ts_ns = st.last_flush_ts_ns;
    tc.cumulative_debt_paid_e8 = st.cumulative_debt_paid_e8;
    tc
}

pub(crate) fn sync_target_to_manual(tc: &TargetCycleController, mc: &mut ManualCycleController) {
    let s = tc.state;
    let flushed = s.cycles_completed != mc.state.cycles_completed
        || s.last_flush_ts_ns > mc.state.last_flush_ts_ns;
    mc.state.cycle_start_w_op_e8 = s.cycle_start_w_op_e8;
    mc.state.liq_debt_e8 = s.liq_debt_e8;
    mc.state.cumulative_debt_paid_e8 = tc.cumulative_debt_paid_e8;
    mc.state.vault_locked_e8 = s.vault_locked_e8;
    if flushed {
        mc.state.cycle_realized_net_e8 = s.cycle_op_gain_e8;
    }
    mc.state.cycle_start_ts_ns = s.cycle_start_ts_ns;
    mc.state.last_flush_ts_ns = s.last_flush_ts_ns;
    mc.state.cycles_completed = s.cycles_completed;
}

pub(crate) fn set_arm_manual_target(arm: &mut ArmRuntime, target_bps: u32, ts_ns: i64) -> u64 {
    arm.note_ts(ts_ns);
    if let (Some(tc), Some(mc)) = (arm.target_cycle.as_ref(), arm.manual_cycle.as_mut()) {
        sync_target_to_manual(tc, mc);
    }
    arm.manual_auto_target_bps = target_bps;
    if target_bps == 0 {
        arm.target_cycle = None;
        return arm
            .manual_cycle
            .as_ref()
            .map_or(0, |m| m.state.cycles_completed);
    }
    arm.target_cycle = arm.manual_cycle.as_ref().map(|mc| {
        let mut tc = sync_manual_to_target(mc, target_bps);
        tc.ensure_started(ts_ns);
        tc
    });
    arm.target_cycle
        .as_ref()
        .map_or(0, |t| t.state.cycles_completed)
}

/// Immediately cancels all pending entry orders across all portfolios without touching exits.
pub(crate) fn cancel_all_pending_entries(arms: &mut [ArmRuntime]) -> usize {
    arms.iter_mut().fold(0usize, |acc, a| {
        acc.saturating_add(a.fifo.purge_pending_entries())
    })
}

impl AblationRunner {
    pub(crate) fn latest_state_meta(
        &self,
        now_ns: i64,
        snaps: &[ArmMetricsSnapshot],
    ) -> LatestStateMeta {
        LatestStateMeta {
            uptime_secs: compute_uptime_secs(self.first_recv_ns, now_ns),
            unlimited_runtime: true,
            global_drain_mode: self.global_drain_mode,
            total_open_positions: snaps.iter().map(|s| s.active_slots).sum(),
            cycle_totals: compute_cycle_totals(snaps.iter().map(|s| (s.arm, s.cycles_completed))),
        }
    }

    pub(crate) fn emit_manual_reject(
        &mut self,
        ts_ns: i64,
        m: RejectMeta,
    ) -> Result<(), DomainError> {
        self.emit_manual_reject_res(ts_ns, m, None)
    }

    pub(crate) fn emit_manual_reject_res(
        &mut self,
        ts_ns: i64,
        m: RejectMeta,
        bounds: Option<(i128, i128)>,
    ) -> Result<(), DomainError> {
        if let Some(p) = self.manual_cmds.as_mut() {
            p.rejected_count = p.rejected_count.saturating_add(1);
        }
        let ai_opt = ArmId::from_manual_name(&m.requested_arm)
            .and_then(|tid| self.policies.iter().position(|p| p.spec().id == tid))
            .or_else(|| {
                self.policies
                    .iter()
                    .position(|p| p.spec().id == ArmId::M4Manual)
            })
            .or_else(|| self.policies.iter().rposition(|p| p.is_manual_arm()));
        let Some(ai) = ai_opt else {
            return Ok(());
        };
        let arm = self.policies[ai].spec().id;
        let Some(v) = self.vaults.as_mut() else {
            return Ok(());
        };
        let base = ManualCommandRejectedRecord {
            ts_ns,
            arm,
            requested_arm: m.requested_arm,
            tier: m.tier,
            cmd_id: m.cmd_id,
            action: m.action,
            symbol: m.symbol,
            side: m.side,
            reason: m.reason.to_owned(),
        };
        v.on_manual_command_rejected(
            ai,
            ManualRejectEvent::from_reject(base, bounds.map(|b| b.0), bounds.map(|b| b.1)),
        )
    }

    pub(crate) fn emit_manual_ack(
        &mut self,
        ai: usize,
        rec: ManualAckEvent,
    ) -> Result<(), DomainError> {
        if let Some(p) = self.manual_cmds.as_mut() {
            p.acks_count = p.acks_count.saturating_add(1);
        }
        let ts_ns = rec.ts_ns;
        self.arms.iter_mut().for_each(|a| a.note_ts(ts_ns));
        let (a, b, s, se) = (&self.arms, &self.books, &self.specs, &self.sig_eng);
        let pulse = build_pulse_from_arms(a, b, s, se, (ts_ns, self.events_total))?;
        let meta = self.latest_state_meta(ts_ns, &pulse.snapshots);
        if let Some(v) = self.vaults.as_mut() {
            v.set_latest_meta(meta);
            v.on_manual_command_ack(ai, rec)?;
            v.flush_latest_state_immediate(self.pulse_seq, &pulse)?;
        }
        Ok(())
    }

    pub(crate) fn exec_set_manual_target(
        &mut self,
        (full_idx, arm_idx): (usize, usize),
        cmd_id: String,
        tier: CapitalTier,
        target_bps: u32,
        ts_ns: i64,
    ) -> Result<(), DomainError> {
        let arm = &mut self.arms[full_idx];
        let cyc = set_arm_manual_target(arm, target_bps, ts_ns);
        let (arm_id, res_after) = (arm.policy.spec().id, arm.ledger.manual_reserve_e8());
        let ack =
            ManualAckEvent::for_target(ts_ns, arm_id, tier, cmd_id, cyc, res_after, target_bps);
        self.emit_manual_ack(arm_idx, ack)
    }

    pub(crate) fn exec_set_global_drain(
        &mut self,
        cmd_id: String,
        enabled: bool,
        ts_ns: i64,
    ) -> Result<(), DomainError> {
        self.global_drain_mode = enabled;
        self.arms.iter_mut().for_each(|a| a.note_ts(ts_ns));
        let cancelled = if enabled {
            cancel_all_pending_entries(&mut self.arms)
        } else {
            0
        };
        let total_open: usize = self.arms.iter().map(|a| a.ledger.positions.len()).sum();
        if let Some(p) = self.manual_cmds.as_mut() {
            p.acks_count = p.acks_count.saturating_add(1);
        }
        let (a, b, s, se) = (&self.arms, &self.books, &self.specs, &self.sig_eng);
        let pulse = build_pulse_from_arms(a, b, s, se, (ts_ns, self.events_total))?;
        let meta = self.latest_state_meta(ts_ns, &pulse.snapshots);
        if let Some(v) = self.vaults.as_mut() {
            v.set_latest_meta(meta);
            v.on_global_drain_mode_changed(ts_ns, cmd_id, enabled, total_open, cancelled)?;
            v.flush_latest_state_immediate(self.pulse_seq, &pulse)?;
        }
        Ok(())
    }
}
