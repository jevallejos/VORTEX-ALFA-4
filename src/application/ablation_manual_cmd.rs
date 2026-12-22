use std::fs;
use std::path::{Path, PathBuf};

use serde_json::Value;

pub use crate::application::ablation_manual_parse::ManualCommandProcessor;
use crate::application::ablation_manual_parse::*;
use crate::application::ablation_manual_reserve::{
    check_close_covered, ManualAckEvent, ManualRejectEvent,
};
use crate::application::ablation_manual_state::*;
use crate::application::ablation_manual_vault::{ack_cyc_ev, ack_pos_ev, finalize_manual_bundle};
use crate::application::ablation_runner::AblationRunner;
use crate::application::ablation_telemetry::ClosedTradeRecord;
use crate::application::ablation_v43_sensors::{
    capture_exit_micro_snap, resolve_exit_queue_wait_ms,
};
use crate::application::ablation_vault_summary::{build_pulse_from_arms, sweep_arm_and_log};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{CapitalTier, ExitReason};
use crate::domain::types::Side;

impl AblationRunner {
    fn emit_manual_reject(&mut self, ts_ns: i64, m: RejectMeta) -> Result<(), DomainError> {
        self.emit_manual_reject_res(ts_ns, m, None)
    }

    fn emit_manual_reject_res(
        &mut self,
        ts_ns: i64,
        m: RejectMeta,
        reserve_bounds: Option<(i128, i128)>,
    ) -> Result<(), DomainError> {
        if let Some(p) = self.manual_cmds.as_mut() {
            p.rejected_count = p.rejected_count.saturating_add(1);
        }
        let Some(ai) = self.policies.iter().position(|p| p.is_manual_arm()) else {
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
        let rec = ManualRejectEvent::from_reject(
            base,
            reserve_bounds.map(|b| b.0),
            reserve_bounds.map(|b| b.1),
        );
        v.on_manual_command_rejected(ai, rec)
    }

    fn emit_manual_ack(&mut self, ai: usize, rec: ManualAckEvent) -> Result<(), DomainError> {
        if let Some(p) = self.manual_cmds.as_mut() {
            p.acks_count = p.acks_count.saturating_add(1);
        }
        let ts_ns = rec.ts_ns;
        self.arms.iter_mut().for_each(|a| a.note_ts(ts_ns));
        if let Some(v) = self.vaults.as_mut() {
            v.on_manual_command_ack(ai, rec)?;
            let ev_tot = self.events_total;
            let pulse = build_pulse_from_arms(
                &self.arms,
                &self.books,
                &self.specs,
                &self.sig_eng,
                (ts_ns, ev_tot),
            )?;
            v.flush_latest_state_immediate(self.pulse_seq, &pulse)?;
        }
        Ok(())
    }

    pub(super) fn step_manual_cmds<F>(
        &mut self,
        r: i64,
        ex: i64,
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let Some(dir) = self
            .manual_cmds
            .as_mut()
            .and_then(|p| p.due(r).then(|| p.cmd_dir.clone()))
        else {
            return Ok(());
        };
        let Ok(rd) = fs::read_dir(&dir) else {
            return Ok(());
        };
        let mut files: Vec<PathBuf> = rd
            .filter_map(Result::ok)
            .map(|e| e.path())
            .filter(|p| {
                let n = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
                p.is_file()
                    && !n.starts_with('.')
                    && p.extension().and_then(|s| s.to_str()) == Some("json")
            })
            .collect();
        files.sort();
        for path in files {
            self.process_one_manual_file(&path, (r, ex), on_trade)?;
        }
        Ok(())
    }

    fn process_one_manual_file<F>(
        &mut self,
        path: &Path,
        ts: (i64, i64),
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let raw = fs::read_to_string(path);
        let _ = fs::remove_file(path);
        let Ok(body) = raw else {
            return self.emit_manual_reject(ts.0, RejectMeta::malformed("io_read_failed"));
        };
        let Ok(val) = serde_json::from_str::<Value>(&body) else {
            return self.emit_manual_reject(ts.0, RejectMeta::malformed("malformed_json"));
        };
        let cmd = match parse_command_value(&val) {
            Ok(c) => c,
            Err(m) => return self.emit_manual_reject(ts.0, *m),
        };
        if let Some(p) = self.manual_cmds.as_mut() {
            if p.dedup.contains(cmd.dedup_key) {
                let m = RejectMeta::for_tier(
                    cmd.cmd_id,
                    cmd.arm,
                    Some(cmd.tier.label()),
                    cmd.action_label,
                    "duplicate_cmd_id",
                );
                return self.emit_manual_reject(ts.0, m);
            }
            p.dedup.record(cmd.dedup_key);
        }
        self.execute_parsed_manual_cmd(cmd, ts, on_trade)
    }

    fn execute_parsed_manual_cmd<F>(
        &mut self,
        cmd: ParsedManualCmd,
        ts: (i64, i64),
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let n_tiers = self.tiers.len().max(1);
        let Some(full_idx) = self
            .arms
            .iter()
            .position(|a| a.policy.is_manual_arm() && a.ledger.tier == cmd.tier)
        else {
            let m = RejectMeta::for_tier(
                cmd.cmd_id,
                cmd.arm,
                Some(cmd.tier.label()),
                cmd.action_label,
                "tier_not_active",
            );
            return self.emit_manual_reject(ts.0, m);
        };
        let idxs = (full_idx, full_idx / n_tiers);
        match cmd.action {
            ManualAction::PositionClose {
                symbol,
                side,
                trade_id,
            } => self.exec_manual_pos_close(
                idxs,
                cmd.cmd_id,
                cmd.tier,
                (symbol, side, trade_id),
                ts,
                on_trade,
            ),
            ManualAction::CycleFlush => {
                self.exec_manual_cycle_flush(idxs, cmd.cmd_id, cmd.tier, ts, on_trade)
            }
        }
    }

    fn exec_manual_pos_close<F>(
        &mut self,
        (full_idx, arm_idx): (usize, usize),
        cmd_id: String,
        tier: CapitalTier,
        (symbol, side, trade_id): (String, Side, Option<u64>),
        ts: (i64, i64),
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let Some(pos) = self.arms[full_idx].ledger.positions.get(&symbol).cloned() else {
            return self.emit_manual_reject(
                ts.0,
                RejectMeta::for_pos(cmd_id, tier, symbol, side, "position_not_found"),
            );
        };
        if pos.side != side {
            return self.emit_manual_reject(
                ts.0,
                RejectMeta::for_pos(cmd_id, tier, symbol, side, "side_mismatch"),
            );
        }
        let (exit_px_e8, net_close_taker_e8) = self.arms[full_idx]
            .ledger
            .position_mtm_e8(&pos, &self.books)?;
        let avail_res = self.arms[full_idx].ledger.manual_reserve_e8();
        let Ok(loss_e8) = check_close_covered(net_close_taker_e8, avail_res) else {
            let req = (-net_close_taker_e8).max(0);
            let meta =
                RejectMeta::for_pos(cmd_id, tier, symbol, side, "insufficient_manual_reserve");
            return self.emit_manual_reject_res(ts.0, meta, Some((req, avail_res)));
        };
        let arm = &mut self.arms[full_idx];
        arm.fifo.cancel_all_for_symbol(&symbol, false, ts.0, ts.1);
        arm.fifo.cancel_all_for_symbol(&symbol, true, ts.0, ts.1);
        let rsn = ExitReason::ManualPositionClose;
        let Some(mut rec) = arm
            .ledger
            .apply_exit_fill(&symbol, exit_px_e8, pos.qty_e8, true, ts.0, rsn)?
        else {
            return Ok(());
        };
        let reimbursed_e8 = arm.ledger.reimburse_manual_close_loss(loss_e8)?;
        rec.record.wallet_after_e8 = arm.ledger.wallet_e8;
        rec.record.drift_e8 = arm.ledger.drift_e8()?;
        let net_e8 = rec.net_pnl_e8;
        rec.record.exit_snap =
            capture_exit_micro_snap(self.sig_eng.symbol_state(&symbol), rec.record.side, ts.0);
        rec.record.exit_queue_wait_ms = resolve_exit_queue_wait_ms(rsn, true, 0);
        self.closed_buf.clear();
        arm.on_closed(&symbol, rec, ts, &mut self.closed_buf)?;
        if let Some(si) = self.spec_reg.index_of(&symbol) {
            arm.manual_cooldown.arm_side(si, side, ts.0);
        }
        let (arm_id, res_after) = (arm.policy.spec().id, arm.ledger.manual_reserve_e8());
        Self::log_closed(
            &mut self.vaults,
            &self.spec_reg,
            arm_idx,
            &self.closed_buf,
            None,
            on_trade,
        )?;
        let books = &self.books;
        sweep_arm_and_log(
            self.vaults.as_mut(),
            &mut self.arms[full_idx],
            arm_idx,
            books,
            ts.0,
        )?;
        let ack = ack_pos_ev(
            ts.0,
            arm_id,
            tier,
            cmd_id,
            (symbol, side, trade_id),
            (exit_px_e8, net_e8, reimbursed_e8, res_after),
        );
        self.emit_manual_ack(arm_idx, ack)
    }

    fn exec_manual_cycle_flush<F>(
        &mut self,
        (full_idx, arm_idx): (usize, usize),
        cmd_id: String,
        tier: CapitalTier,
        ts: (i64, i64),
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let (arm, books, sig_eng) = (&mut self.arms[full_idx], &self.books, &self.sig_eng);
        let Some(mut mc) = arm.manual_cycle.take() else {
            return self.emit_manual_reject(ts.0, RejectMeta::malformed("manual_cycle_missing"));
        };
        self.closed_buf.clear();
        let res = mc.close_all_and_flush(ts, &mut arm.ledger, books, sig_eng, |ledger, rec| {
            let b = finalize_manual_bundle(
                &mut arm.mae,
                &mut arm.hold,
                &mut arm.pruning,
                &mut arm.forensics,
                ledger,
                &rec,
            );
            self.closed_buf.push(b);
            Ok(())
        });
        arm.manual_cycle = Some(mc);
        let (cf_ev, closed_syms) = res?;
        for sym in collect_fifo_symbols(&arm.fifo, &closed_syms) {
            arm.fifo.cancel_all_for_symbol(&sym, false, ts.0, ts.1);
            arm.fifo.cancel_all_for_symbol(&sym, true, ts.0, ts.1);
        }
        arm.green_tp.clear();
        arm.taker_sent.clear();
        let (arm_id, res_after) = (arm.policy.spec().id, arm.ledger.manual_reserve_e8());
        Self::log_closed(
            &mut self.vaults,
            &self.spec_reg,
            arm_idx,
            &self.closed_buf,
            None,
            on_trade,
        )?;
        if let Some(v) = self.vaults.as_mut() {
            v.on_cycle_flush(arm_idx, tier, &cf_ev)?;
        }
        let ack = ack_cyc_ev(
            ts.0,
            arm_id,
            tier,
            cmd_id,
            (cf_ev.reds_closed, cf_ev.net_post_e8, cf_ev.cycle_num),
            res_after,
        );
        self.emit_manual_ack(arm_idx, ack)
    }
}
