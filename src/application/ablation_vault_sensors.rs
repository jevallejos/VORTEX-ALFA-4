pub(crate) use crate::application::ablation_policy_ops::dispatch_entry_signal;
use crate::application::{
    ablation_flight_recorder::{
        FlightRecorder, FlightTrigger, FAST_DD_500BP_MAX_SECS, NEAR_LIQ_10PCT_MAE_BPS,
    },
    ablation_hooks::ret_bps,
    ablation_post_abort::AbortedEntryMeta,
    ablation_pruning::{PruneEvent, PruneRule},
    ablation_shield_veto::{ShieldVetoInfo, ShieldVetoRecord, SlotVetoInfo},
    ablation_telemetry::{ClosedTradeRecord, OpenPosition},
    ablation_vault::AblationVaultHub,
    ablation_vault_events::VaultEventRecord,
};
use crate::domain::cycle_flush::CycleFlushEvent;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::*;
use crate::domain::treasury::TreasurySweepEvent;
use crate::domain::types::Side;

type Res<T = ()> = Result<T, DomainError>;

impl AblationVaultHub {
    pub fn on_slot_veto_signal(
        &mut self,
        (ai, ti, si): (usize, usize, usize),
        tier: CapitalTier,
        sig: &EntrySignal,
        info: SlotVetoInfo,
        ts_ns: i64,
    ) -> Res {
        let side_idx = usize::from(sig.side != Side::Long);
        let v = self.vmut(ai)?;
        if v.veto_dedup.should_emit(ti, si, side_idx, ts_ns) {
            let ev = VaultEventRecord::slot_veto(ts_ns, v.arm_id, tier, sig, info);
            self.log_ev(ai, ts_ns, &ev, "slot_veto")?;
        }
        Ok(())
    }

    pub fn on_queue_abort(
        &mut self,
        ai: usize,
        t: CapitalTier,
        sym: &str,
        rsn: QueueAbortReason,
        n: u64,
        ts: i64,
    ) -> Res {
        if n == 0 || t != CapitalTier::tier100() {
            return Ok(());
        }
        let ev = VaultEventRecord::queue_abort(ts, self.vmut(ai)?.arm_id, t, sym, rsn, n);
        self.log_ev(ai, ts, &ev, "queue_abort")
    }

    pub fn on_post_abort_push(&mut self, ai: usize, si: usize, ts_ns: i64, meta: AbortedEntryMeta) {
        if let Ok(a8) = u8::try_from(ai) {
            _ = self.post_abort.push_abort(a8, si, ts_ns, meta);
        }
    }

    /// Logs funding settlement (`(funding_rate, mark_price_e8, funding_cost_e8, cum_funding_e8)`).
    pub fn on_funding_settlement(
        &mut self,
        ai: usize,
        t: CapitalTier,
        trade_id: u64,
        sym: &str,
        st: (f64, i64, i128, i128),
        ts: i64,
    ) -> Res {
        let ev = VaultEventRecord::funding(ts, self.vmut(ai)?.arm_id, t, trade_id, sym, st);
        self.log_ev(ai, ts, &ev, "funding")
    }

    pub fn on_vault_sweep(&mut self, ai: usize, t: CapitalTier, sw: &TreasurySweepEvent) -> Res {
        let ev = VaultEventRecord::from_sweep(self.vmut(ai)?.arm_id, t, sw);
        self.log_ev(ai, sw.ts_ns, &ev, "vault_sweep")
    }

    pub fn on_prune_action(&mut self, ai: usize, t: CapitalTier, pe: &PruneEvent) -> Res {
        let v = self.vmut(ai)?;
        let (arm, counts) = (v.arm_id, v.tier_prunes.entry(t).or_insert([0; 3]));
        match pe.rule {
            PruneRule::AntiStub => counts[0] += 1,
            PruneRule::BreakevenDecay => counts[1] += 1,
            PruneRule::Emergency => counts[2] += 1,
            PruneRule::None => {}
        }
        let ev = VaultEventRecord::from_prune(arm, t, pe);
        self.log_ev(ai, pe.ts_ns, &ev, "prune_action")
    }

    pub fn on_cycle_flush(&mut self, ai: usize, t: CapitalTier, cf: &CycleFlushEvent) -> Res {
        let ev = VaultEventRecord::from_cycle_flush(self.vmut(ai)?.arm_id, t, cf);
        self.log_ev(ai, cf.ts_ns, &ev, "cycle_flush")
    }

    pub fn on_feeder_status(&mut self, ts: i64, st: &str, dt: &str) -> Res {
        self.on_feeder_status_rss(ts, st, dt, 0, 0)
    }

    pub fn on_feeder_status_rss(
        &mut self,
        ts: i64,
        st: &str,
        dt: &str,
        engine_rss_kib: u64,
        feeder_rss_kib: u64,
    ) -> Res {
        self.observe_event_ts(ts);
        for v in &mut self.arm_vaults {
            let ev =
                VaultEventRecord::feeder_rss(ts, v.arm_id, st, dt, engine_rss_kib, feeder_rss_kib);
            crate::application::ablation_io::write_jsonl_buffered(
                &mut v.writers[1],
                &ev,
                "feeder_status",
            )?;
        }
        Ok(())
    }

    pub fn on_book_l2_sensor(
        &mut self,
        si: usize,
        ts_ns: i64,
        bid: (i64, i64),
        ask: (i64, i64),
        sigma_60s_bps: f64,
        hawkes_rho: f64,
    ) {
        self.on_book_l2_sensor_l5(si, ts_ns, (bid, ask, (0, 0)), (sigma_60s_bps, hawkes_rho));
    }

    pub fn on_book_l2_sensor_l5(
        &mut self,
        si: usize,
        ts_ns: i64,
        book: ((i64, i64), (i64, i64), (i128, i128)),
        micro: (f64, f64),
    ) {
        self.market_1m
            .on_book_l2_with_l5(si, book.0, book.1, book.2);
        self.market_1m.on_hawkes(si, micro.1);
        self.flight_recorder
            .on_book_l2(si, ts_ns, book.0, book.1, micro.0, micro.1);
    }

    pub fn on_trade_sensor(
        &mut self,
        si: usize,
        ts_ns: i64,
        side: Side,
        (price_e8, qty_e8): (i64, i64),
        (sigma_60s_bps, hawkes_rho): (f64, f64),
    ) {
        self.market_1m.on_trade(si, side, price_e8, qty_e8);
        self.market_1m.on_hawkes(si, hawkes_rho);
        self.post_abort.on_trade(si, side, price_e8, ts_ns);
        self.flight_recorder.on_trade(
            si,
            ts_ns,
            side,
            (price_e8, qty_e8),
            (sigma_60s_bps, hawkes_rho),
        );
    }

    pub fn on_funding_sensor(
        &mut self,
        si: usize,
        ts_ns: i64,
        funding_rate: f64,
        mark_px_e8: i64,
        index_px_e8: i64,
    ) {
        self.on_funding_sensor_with_oi(si, ts_ns, funding_rate, mark_px_e8, index_px_e8, None);
    }

    pub fn on_funding_sensor_with_oi(
        &mut self,
        si: usize,
        ts_ns: i64,
        funding_rate: f64,
        mark_px_e8: i64,
        index_px_e8: i64,
        open_interest_e8: Option<i128>,
    ) {
        self.market_1m.on_funding_tick_with_oi(
            si,
            funding_rate,
            mark_px_e8,
            index_px_e8,
            open_interest_e8,
        );
        self.flight_recorder.on_funding_tick(si, ts_ns, mark_px_e8);
    }

    fn emit_flight_bb(
        &mut self,
        (ai, si): (usize, usize),
        meta: (CapitalTier, &str, Side, FlightTrigger),
        tid: u64,
        px: (i64, i64, f64),
        ts_ns: i64,
    ) -> Res {
        let arm_id = self.vmut(ai)?.arm_id;
        let dl = FlightRecorder::calc_dist_liq_pct(px.2);
        let m = (arm_id, meta.0, meta.1, meta.2, meta.3);
        if let Some(rec) = self.flight_recorder.try_build_record_with_tid(
            (ai, si),
            m,
            tid,
            (px.0, px.1, px.2, dl),
            ts_ns,
        ) {
            let ev = VaultEventRecord::FlightBlackbox60s(rec);
            self.log_ev(ai, ts_ns, &ev, "flight_bb")?;
        }
        Ok(())
    }

    pub fn on_near_liq_check(
        &mut self,
        (ai, tier, si, tid): (usize, CapitalTier, usize, u64),
        p: &mut OpenPosition,
        mark_px_e8: i64,
        ts_ns: i64,
    ) -> Res {
        if p.traj.near_liq_10pct_fired() || p.entry_px_e8 <= 0 || mark_px_e8 <= 0 {
            return Ok(());
        }
        let ret = ret_bps(p.side, p.entry_px_e8, mark_px_e8);
        let mae = [0.0, (-ret).max(0.0)][usize::from(ret.is_finite())];
        if mae < NEAR_LIQ_10PCT_MAE_BPS {
            return Ok(());
        }
        p.traj.mark_near_liq_10pct_fired();
        let m = (tier, p.symbol.as_str(), p.side, FlightTrigger::NearLiq10pct);
        self.emit_flight_bb((ai, si), m, tid, (p.entry_px_e8, mark_px_e8, mae), ts_ns)
    }

    pub fn on_fast_dd_500bp_check(
        &mut self,
        (ai, tier, si, tid): (usize, CapitalTier, usize, u64),
        p: &mut OpenPosition,
        mpx: i64,
        ts: i64,
    ) -> Res {
        let fast = p
            .traj
            .sec_to_mae_500_bp()
            .is_some_and(|s| s <= FAST_DD_500BP_MAX_SECS);
        if p.traj.fast_dd_500bp_fired() || p.entry_px_e8 <= 0 || mpx <= 0 || !fast {
            return Ok(());
        }
        p.traj.mark_fast_dd_500bp_fired();
        let ret = ret_bps(p.side, p.entry_px_e8, mpx);
        let mae = [0.0, (-ret).max(0.0)][usize::from(ret.is_finite())];
        let m = (tier, p.symbol.as_str(), p.side, FlightTrigger::FastDd500bp);
        self.emit_flight_bb((ai, si), m, tid, (p.entry_px_e8, mpx, mae), ts)
    }

    pub(super) fn emit_liq_blackbox(
        &mut self,
        (ai, rsi, tid): (usize, Option<usize>, u64),
        r: &ClosedTradeRecord,
        close_ts_ns: i64,
        liq_px: Option<i64>,
        mae_bps: f64,
    ) -> Res {
        let Some(si) = rsi else {
            return Ok(());
        };
        let mark_px = liq_px.unwrap_or(r.exit_px_e8);
        let eff_mae = [0.0, mae_bps.max(0.0)][usize::from(mae_bps.is_finite())];
        let m = (
            r.tier,
            r.symbol.as_str(),
            r.side,
            FlightTrigger::IsolatedLiquidation,
        );
        self.emit_flight_bb(
            (ai, si),
            m,
            tid,
            (r.entry_px_e8, mark_px, eff_mae),
            close_ts_ns,
        )
    }

    pub fn on_shield_veto_signal(
        &mut self,
        (ai, si): (usize, usize),
        tier: CapitalTier,
        sig: &EntrySignal,
        info: ShieldVetoInfo,
        (med_4h_bps, med_2h_bps): (f32, f32),
        ts_ns: i64,
    ) -> Res {
        if tier != CapitalTier::tier100()
            || !self
                .shield_dedup
                .should_emit(ai, si, sig.side, info.layer, ts_ns)
        {
            return Ok(());
        }
        let arm = self.vmut(ai)?.arm_id;
        let mark_e8 = self.market_1m.last_mark_e8(si);
        let (min_bid_l1_e8, min_ask_l1_e8) = self.market_1m.current_min_l1_sides(si);
        let rec = ShieldVetoRecord {
            ts_ns,
            arm,
            tier,
            symbol: sig.symbol.clone(),
            side: sig.side,
            layer: info.layer,
            mid_e8: info.mid_e8,
            mark_e8,
            sigma_60s_bps: info.sigma_60s_bps,
            med_4h_bps,
            med_2h_bps,
            spread_bps: info.spread_bps,
            min_bid_l1_e8,
            min_ask_l1_e8,
            dir_drift_6h_bps: info.dir_drift_6h_bps,
        };
        let ev = VaultEventRecord::ShieldVetoSignal(rec);
        self.log_ev(ai, ts_ns, &ev, "shield_veto")
    }
}
