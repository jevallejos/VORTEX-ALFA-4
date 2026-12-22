use std::collections::BTreeMap;

use crate::application::ablation_hooks::{bbo_px, gross_e8};
use crate::application::ablation_ledger::{c_add, c_sub, OpenPosition, PortfolioLedger, Res};
use crate::domain::signals::ablation_types::{ArmId, CLIP_DEN, CLIP_NUM};
use crate::domain::treasury::{TreasurySnapshot, TreasuryState, TreasurySweepEvent};
use crate::domain::types::Side;

pub(crate) type BookMap = BTreeMap<String, (i64, i64)>;

impl PortfolioLedger {
    pub fn enable_treasury(&mut self, w_cap_e8: Option<i128>) {
        self.treasury = Some(TreasuryState::for_w0(self.initial_wallet_e8, w_cap_e8));
    }
    pub fn vault_locked_e8(&self) -> i128 {
        self.treasury
            .map_or(self.cycle_meta.vault_locked_e8, |t| t.vault_locked_e8)
    }
    pub fn manual_reserve_e8(&self) -> i128 {
        self.manual_reserve.manual_reserve_e8
    }
    pub fn manual_win_mod5(&self) -> u8 {
        self.manual_reserve.win_mod5()
    }
    pub fn total_wallet_e8(&self) -> Res<i128> {
        let wv = c_add(self.wallet_e8, self.vault_locked_e8(), "tot_w")?;
        c_add(wv, self.manual_reserve_e8(), "tot_w_mr")
    }
    pub fn apply_manual_reserve_win(&mut self, net_pnl_e8: i128) -> Res<i128> {
        if self.arm != ArmId::M4Manual || net_pnl_e8 <= 0 {
            return Ok(0);
        }
        let mr = &mut self.manual_reserve;
        mr.manual_win_count = mr.manual_win_count.saturating_add(1);
        if !mr.manual_win_count.is_multiple_of(5) {
            return Ok(0);
        }
        let dep = net_pnl_e8.min(self.wallet_e8.max(0));
        if dep <= 0 {
            return Ok(0);
        }
        self.wallet_e8 = c_sub(self.wallet_e8, dep, "mr_dep_w")?;
        let mr = &mut self.manual_reserve;
        mr.manual_reserve_e8 = c_add(mr.manual_reserve_e8, dep, "mr_dep_r")?;
        mr.manual_reserve_deposits_e8 = c_add(mr.manual_reserve_deposits_e8, dep, "mr_dep_tot")?;
        self.update_max_drift()?;
        Ok(dep)
    }
    pub fn reimburse_manual_close_loss(&mut self, loss_e8: i128) -> Res<i128> {
        if self.arm != ArmId::M4Manual || loss_e8 <= 0 {
            return Ok(0);
        }
        if loss_e8 > self.manual_reserve.manual_reserve_e8 {
            return Err(crate::domain::error::DomainError::InvalidStatParam(
                "insufficient_manual_reserve",
            ));
        }
        self.manual_reserve.manual_reserve_e8 =
            c_sub(self.manual_reserve.manual_reserve_e8, loss_e8, "mr_use_r")?;
        self.wallet_e8 = c_add(self.wallet_e8, loss_e8, "mr_use_w")?;
        let mr = &mut self.manual_reserve;
        mr.manual_reserve_used_e8 = c_add(mr.manual_reserve_used_e8, loss_e8, "mr_use_tot")?;
        mr.manual_reserve_reimbursements = mr.manual_reserve_reimbursements.saturating_add(1);
        self.update_max_drift()?;
        Ok(loss_e8)
    }
    pub fn realized_net_e8(&self) -> Res<i128> {
        let g_f = c_sub(self.cumulative_gross_pnl_e8, self.cumulative_fees_e8, "rn1")?;
        c_sub(g_f, self.cumulative_funding_e8, "rn2")
    }
    pub fn w_op_e8(&self) -> i128 {
        let fb = self
            .initial_wallet_e8
            .saturating_add(self.cycle_meta.compound_e8);
        let w = self.cycle_meta.w_op_e8.unwrap_or(fb);
        self.treasury.map_or(w, |t| t.w_op_e8())
    }
    pub fn effective_clip_e8(&self) -> i128 {
        self.w_op_e8().saturating_mul(CLIP_NUM) / CLIP_DEN
    }
    pub fn apply_cycle_vault_transfer(&mut self, amt: i128) -> Res<()> {
        if amt > 0 {
            self.wallet_e8 = c_sub(self.wallet_e8, amt, "cyc_w")?;
            let cm = &mut self.cycle_meta;
            cm.vault_locked_e8 = c_add(cm.vault_locked_e8, amt, "cyc_vl")?;
        }
        self.cycle_meta.w_op_e8 = Some(self.wallet_e8.max(0));
        self.cycle_meta.compound_e8 = self.wallet_e8.saturating_sub(self.initial_wallet_e8).max(0);
        self.update_max_drift()
    }
    pub(crate) fn tr_pnl(&mut self, d: i128) {
        if let Some(tr) = self.treasury.as_mut() {
            tr.on_realized_pnl(d);
        }
    }
    pub fn treasury_snapshot(&self) -> Option<TreasurySnapshot> {
        self.treasury.map(|t| t.snapshot())
    }
    pub fn drift_e8(&self) -> Res<i128> {
        let exp = c_add(self.initial_wallet_e8, self.realized_net_e8()?, "dexp")?;
        c_sub(self.total_wallet_e8()?, exp, "dsub")
    }
    pub(crate) fn update_max_drift(&mut self) -> Res<()> {
        let mut d = self.drift_e8()?.abs();
        if let Some(tr) = self.treasury {
            d = d.max(tr.assert_invariants(self.wallet_e8, self.realized_net_e8()?));
        }
        self.max_abs_drift_e8 = self.max_abs_drift_e8.max(d);
        Ok(())
    }
    pub fn try_sweep_vault(&mut self, books: &BookMap, ts: i64) -> Res<Option<TreasurySweepEvent>> {
        if self.treasury.is_none() {
            return Ok(None);
        }
        let upnl = self.compute_unrealized_mtm_e8(books)?;
        let ev = self
            .treasury
            .as_mut()
            .and_then(|tr| tr.try_sweep_vault(self.wallet_e8, upnl, ts));
        if let Some(sw) = ev {
            self.wallet_e8 = c_sub(self.wallet_e8, sw.amount_e8, "sweep_w")?;
            self.update_max_drift()?;
        }
        Ok(ev)
    }
    pub fn locked_margin_e8(&self) -> i128 {
        self.positions
            .values()
            .fold(0, |a, p| a.saturating_add(p.margin_e8))
    }
    pub fn free_wallet_e8(&self, pending_entry_margin_e8: i128) -> i128 {
        self.wallet_e8
            .saturating_sub(self.locked_margin_e8())
            .saturating_sub(pending_entry_margin_e8)
    }
    pub fn slot_counts(&self) -> (usize, usize, usize) {
        let l = self
            .positions
            .values()
            .filter(|p| p.side == Side::Long)
            .count();
        (self.positions.len(), l, self.positions.len() - l)
    }
    pub fn position_mtm_e8(&self, p: &OpenPosition, books: &BookMap) -> Res<(i64, i128)> {
        let px = bbo_px(books, p);
        let gross = gross_e8(p.side, p.entry_px_e8, px, p.qty_e8)?;
        let fee = self.calc_fee(px, p.qty_e8, true)?;
        Ok((px, c_sub(gross, fee, "upnl_sub")?))
    }
    pub fn compute_unrealized_mtm_e8(&self, books: &BookMap) -> Res<i128> {
        self.positions.values().try_fold(0i128, |a, p| {
            c_add(a, self.position_mtm_e8(p, books)?.1, "upnl_sum")
        })
    }
    pub(crate) fn record_capacity_veto(&mut self, all_slots: bool, blocked_side: Side) {
        for p in self.positions.values_mut() {
            if all_slots || p.side == blocked_side {
                p.vetoes_caused_while_open = p.vetoes_caused_while_open.saturating_add(1);
            }
        }
    }
}
