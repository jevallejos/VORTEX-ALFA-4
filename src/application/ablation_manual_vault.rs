use std::collections::BTreeSet;
use std::path::Path;

use crate::application::ablation_fifo::FifoDualClockEngine;
use crate::application::ablation_fifo_types::WireAction;

use crate::application::ablation_forensics::ForensicTracker;
use crate::application::ablation_hooks::ClosedTradeBundle;
use crate::application::ablation_io::flush_writers;
use crate::application::ablation_ledger::PortfolioLedger;
use crate::application::ablation_manual_reserve::{ManualAckEvent, ManualRejectEvent};
use crate::application::ablation_manual_state::{ManualCommandAckRecord, MANUAL_COOLDOWN_NS};
use crate::application::ablation_metrics::{AblationPulse, RingQuantileBuffer};
use crate::application::ablation_operator_ctrl::LatestStateMeta;
use crate::application::ablation_pruning::PruningTracker;
use crate::application::ablation_telemetry::LedgerClose;
use crate::application::ablation_vault::AblationVaultHub;
use crate::application::ablation_vault_events::VaultEventRecord;
use crate::application::ablation_vault_summary::write_latest_state;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier};
use crate::domain::types::Side;

impl AblationVaultHub {
    pub(crate) fn set_latest_meta(&mut self, meta: LatestStateMeta) {
        self.latest_meta = meta;
    }

    pub fn on_global_drain_mode_changed(
        &mut self,
        ts_ns: i64,
        cmd_id: String,
        enabled: bool,
        total_open_positions: usize,
        pending_entries_cancelled: usize,
    ) -> Result<(), DomainError> {
        if let Some(first_arm) = self.arm_vaults.first().map(|v| v.arm_id) {
            let ev = VaultEventRecord::GlobalDrainModeChanged {
                ts_ns,
                arm: first_arm,
                cmd_id,
                enabled,
                total_open_positions,
                pending_entries_cancelled,
            };
            self.log_ev(0, ts_ns, &ev, "global_drain")?;
        }
        for v in &mut self.arm_vaults {
            flush_writers(&mut v.writers)?;
        }
        Ok(())
    }

    pub fn on_manual_command_ack(
        &mut self,
        ai: usize,
        rec: ManualAckEvent,
    ) -> Result<(), DomainError> {
        let ts = rec.ts_ns;
        self.log_ev(
            ai,
            ts,
            &VaultEventRecord::ManualCommandAck(rec),
            "manual_ack",
        )?;
        flush_writers(&mut self.vmut(ai)?.writers)
    }

    pub fn on_manual_command_rejected(
        &mut self,
        ai: usize,
        rec: ManualRejectEvent,
    ) -> Result<(), DomainError> {
        let ts = rec.ts_ns;
        let ev = VaultEventRecord::ManualCommandRejected(rec);
        self.log_ev(ai, ts, &ev, "manual_reject")?;
        flush_writers(&mut self.vmut(ai)?.writers)
    }

    pub fn flush_latest_state_immediate(
        &mut self,
        pulse_seq: u64,
        pulse: &AblationPulse,
    ) -> Result<(), DomainError> {
        self.observe_event_ts(pulse.ts_ns);
        for v in &mut self.arm_vaults {
            flush_writers(&mut v.writers)?;
        }
        let rid = self.run_id_str().to_owned();
        write_pulse_state(&self.root_dir, rid, pulse_seq, pulse, &self.latest_meta)
    }
}

fn write_pulse_state(
    root_dir: &Path,
    rid: String,
    pulse_seq: u64,
    pulse: &AblationPulse,
    meta: &LatestStateMeta,
) -> Result<(), DomainError> {
    let dr = pulse
        .snapshots
        .iter()
        .fold(0, |a, s| a.max(s.max_abs_drift_e8));
    write_latest_state(
        root_dir,
        rid,
        (pulse_seq, pulse.ts_ns),
        (pulse.events_processed, dr),
        meta,
        (&pulse.snapshots, &pulse.open_positions),
    )
}

pub(crate) fn finalize_manual_bundle(
    mae: &mut RingQuantileBuffer,
    hold: &mut RingQuantileBuffer,
    pruning: &mut PruningTracker,
    forensics: &mut ForensicTracker,
    ledger: &PortfolioLedger,
    rec: &LedgerClose,
) -> ClosedTradeBundle {
    let rule = pruning.resolve_close_rule(&rec.record.symbol, rec.reason);
    let mut b = forensics.finalize_close(rec, ledger.treasury_snapshot(), rule);
    mae.push(rec.mae_bps);
    hold.push(rec.hold_secs);
    (b.vault_locked_e8, b.effective_clip_e8) =
        (ledger.vault_locked_e8(), ledger.effective_clip_e8());
    b.compound_e8 = ledger
        .w_op_e8()
        .saturating_sub(ledger.initial_wallet_e8)
        .max(0);
    b
}

pub(crate) fn ack_pos_ev(
    ts_ns: i64,
    arm: ArmId,
    tier: CapitalTier,
    cmd_id: String,
    pos: (String, Side, Option<u64>),
    res: (i64, i128, i128, i128),
) -> ManualAckEvent {
    ManualAckEvent::from_ack(
        ack_pos(ts_ns, arm, tier, cmd_id, pos, (res.0, res.1)),
        res.2,
        res.3,
    )
}

pub(crate) fn ack_cyc_ev(
    ts_ns: i64,
    arm: ArmId,
    tier: CapitalTier,
    cmd_id: String,
    cyc: (usize, i128, u64),
    reserve_after_e8: i128,
) -> ManualAckEvent {
    ManualAckEvent::from_ack(
        ack_cycle(ts_ns, arm, tier, cmd_id, cyc),
        0,
        reserve_after_e8,
    )
}

pub(crate) fn ack_pos(
    ts_ns: i64,
    arm: ArmId,
    tier: CapitalTier,
    cmd_id: String,
    (symbol, side, trade_id): (String, Side, Option<u64>),
    (exit_px_e8, realized_net_e8): (i64, i128),
) -> ManualCommandAckRecord {
    ManualCommandAckRecord {
        ts_ns,
        arm,
        tier,
        cmd_id,
        action: "ManualPositionClose".into(),
        symbol: Some(symbol),
        side: Some(side),
        trade_id,
        closed_count: 1,
        exit_px_e8: Some(exit_px_e8),
        realized_net_e8,
        cooldown_until_ns: Some(ts_ns.saturating_add(MANUAL_COOLDOWN_NS)),
        cycles_completed: None,
    }
}

pub(crate) fn ack_cycle(
    ts_ns: i64,
    arm: ArmId,
    tier: CapitalTier,
    cmd_id: String,
    (closed_count, realized_net_e8, cycle_num): (usize, i128, u64),
) -> ManualCommandAckRecord {
    ManualCommandAckRecord {
        ts_ns,
        arm,
        tier,
        cmd_id,
        action: "ManualCycleFlush".into(),
        symbol: None,
        side: None,
        trade_id: None,
        closed_count,
        exit_px_e8: None,
        realized_net_e8,
        cooldown_until_ns: None,
        cycles_completed: Some(cycle_num),
    }
}

pub(crate) fn collect_fifo_symbols(fifo: &FifoDualClockEngine, syms: &[String]) -> Vec<String> {
    let mut set: BTreeSet<String> = syms.iter().cloned().collect();
    set.extend(fifo.resting_orders().map(|o| o.symbol.clone()));
    for cmd in fifo.in_flight() {
        match &cmd.action {
            WireAction::Place(p) => {
                set.insert(p.symbol.clone());
            }
            WireAction::TakerClose { symbol, .. } => {
                set.insert(symbol.clone());
            }
            _ => {}
        }
    }
    set.into_iter().collect()
}
