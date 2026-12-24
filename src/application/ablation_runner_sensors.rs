use crate::application::{
    ablation_runner::AblationRunner, ablation_telemetry::ClosedTradeRecord,
    ablation_v43_sensors::read_engine_rss_kib,
};
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::LiveEvent;

impl AblationRunner {
    pub fn record_feeder_status(&mut self, ts: i64, st: &str, dt: &str) -> Result<(), DomainError> {
        self.record_feeder_status_rss(ts, st, dt, 0)
    }

    pub fn record_feeder_status_rss(
        &mut self,
        ts: i64,
        st: &str,
        dt: &str,
        feeder_rss_kib: u64,
    ) -> Result<(), DomainError> {
        if ts > 0 {
            self.first_recv_ns.get_or_insert(ts);
        }
        self.last_recv_ns = self.last_recv_ns.max(ts);
        let eng_rss = read_engine_rss_kib();
        self.vaults.as_mut().map_or(Ok(()), |v| {
            v.on_feeder_status_rss(ts, st, dt, eng_rss, feeder_rss_kib)
        })
    }

    pub(super) fn step_manual_and_live_matrix<F>(
        &mut self,
        r: i64,
        ex: i64,
        on_trade: &mut F,
    ) -> Result<(), DomainError>
    where
        F: FnMut(&ClosedTradeRecord) -> Result<(), DomainError>,
    {
        let acks_before = self.manual_cmds.as_ref().map_or(0, |p| p.acks_count);
        self.step_manual_cmds(r, ex, on_trade)?;
        let acked = self.manual_cmds.as_ref().map_or(0, |p| p.acks_count) > acks_before;
        if acked || self.live_matrix.as_mut().is_some_and(|lm| lm.is_due(r)) {
            self.flush_live_matrix_now(r, "RUNNING")?;
        }
        Ok(())
    }

    pub(super) fn feed_vault_sensors(&mut self, ev: &LiveEvent, r: i64) {
        let Some(v) = self.vaults.as_mut() else {
            return;
        };
        let sym = ev.symbol();
        let Some(si) = self.spec_reg.index_of(sym) else {
            return;
        };
        let st = self.sig_eng.symbol_state(sym);
        let (sg, rho) = st.map_or((0.0, 0.0), |s| (s.sigma_60s_bps(), s.hawkes_rho_at(r)));
        match ev {
            LiveEvent::BookL2 {
                bids,
                asks,
                bid_l5_e8,
                ask_l5_e8,
                ..
            } => {
                if let (Some(&[bp, bq]), Some(&[ap, aq])) = (bids.first(), asks.first()) {
                    v.on_book_l2_sensor_l5(
                        si,
                        r,
                        ((bp, bq), (ap, aq), (*bid_l5_e8, *ask_l5_e8)),
                        (sg, rho),
                    );
                }
            }
            LiveEvent::Trade {
                side,
                price_e8,
                qty_e8,
                ..
            } => v.on_trade_sensor(si, r, *side, (*price_e8, *qty_e8), (sg, rho)),
            LiveEvent::FundingTick {
                funding_rate,
                mark_price_e8,
                index_price_e8,
                open_interest_e8,
                ..
            } => v.on_funding_sensor_with_oi(
                si,
                r,
                *funding_rate,
                *mark_price_e8,
                *index_price_e8,
                *open_interest_e8,
            ),
            _ => {}
        }
    }

    pub(super) fn observe_storm_shield(&mut self, ev: &LiveEvent, si: usize, ts_ns: i64) {
        if matches!(ev, LiveEvent::BookL2 { .. } | LiveEvent::Trade { .. }) {
            if let Some(st) = self.sig_eng.symbol_state(ev.symbol()) {
                self.storm_shield
                    .observe_tick(si, ts_ns, st.sigma_60s_bps());
            }
        } else {
            self.storm_shield.flush_symbol_before(si, ts_ns);
        }
    }

    pub(super) fn observe_dir_drift(&mut self, ev: &LiveEvent, si: usize, ts_ns: i64) {
        if let LiveEvent::BookL2 { bids, asks, .. } = ev {
            if let (Some(&[bp, bq]), Some(&[ap, aq])) = (bids.first(), asks.first()) {
                if bp > 0 && ap >= bp && bq > 0 && aq > 0 {
                    let mid_e8 = ((i128::from(bp) + i128::from(ap)) >> 1) as i64;
                    self.dir_drift.observe_tick(si, ts_ns, mid_e8);
                    return;
                }
            }
        }
        self.dir_drift.flush_symbol_before(si, ts_ns);
    }
}
