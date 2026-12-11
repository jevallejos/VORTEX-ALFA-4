use serde::{Deserialize, Serialize};

pub use crate::domain::cycle_flush_types::*;

#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CycleFlushState {
    pub variant: CycleFlushVariant,
    pub phase: CyclePhase,
    pub entry_freeze: bool,
    pub early_armed: bool,
    pub cycle_start_ts_ns: Option<i64>,
    pub last_eval_ts_ns: Option<i64>,
    pub theta_v3_e6: i128,
    pub last_v3_ramp_ts_ns: Option<i64>,
    pub v3_cap_reached_ts_ns: Option<i64>,
    pub r_min_bps: Option<i64>,
    pub r_stall_ref_bps: Option<i64>,
    pub armed_since_ts_ns: Option<i64>,
    pub last_r_min_ts_ns: Option<i64>,
    pub exec_start_ts_ns: Option<i64>,
    pub cycles_completed: u64,
    pub limbo_ns: i128,
}

impl CycleFlushState {
    /// Initializes a fresh cycle-flush state machine in `Locked24h` with `theta_v3 = 1000 bps`.
    #[must_use]
    pub const fn new(variant: CycleFlushVariant) -> Self {
        Self {
            variant,
            phase: CyclePhase::Locked24h,
            entry_freeze: false,
            early_armed: false,
            cycle_start_ts_ns: None,
            last_eval_ts_ns: None,
            theta_v3_e6: (THETA_V3_START_BPS as i128) * THETA_V3_UNIT_PER_BPS,
            last_v3_ramp_ts_ns: None,
            v3_cap_reached_ts_ns: None,
            r_min_bps: None,
            r_stall_ref_bps: None,
            armed_since_ts_ns: None,
            last_r_min_ts_ns: None,
            exec_start_ts_ns: None,
            cycles_completed: 0,
            limbo_ns: 0,
        }
    }

    /// Lazily anchors `cycle_start_ts_ns` and `last_eval_ts_ns` on first event timestamp.
    pub fn ensure_started(&mut self, ts_ns: i64) {
        if self.cycle_start_ts_ns.is_none() {
            self.cycle_start_ts_ns = Some(ts_ns);
        }
        if self.last_eval_ts_ns.is_none() {
            self.last_eval_ts_ns = Some(ts_ns);
        }
    }

    /// Returns active threshold `theta` in bps for `elapsed_ns`, or `None` while locked.
    #[must_use]
    pub const fn active_theta_bps(&self, elapsed_ns: i64) -> Option<i64> {
        match self.variant {
            CycleFlushVariant::V1 => theta_v1_bps(elapsed_ns),
            CycleFlushVariant::V2 => theta_v2_bps(elapsed_ns),
            CycleFlushVariant::V3 if elapsed_ns < LOCKED_24H_NS => {
                if self.early_armed {
                    Some(THETA_V3_EARLY_BPS)
                } else {
                    None
                }
            }
            CycleFlushVariant::V3 => Some((self.theta_v3_e6 / THETA_V3_UNIT_PER_BPS) as i64),
        }
    }

    /// Evaluates cycle phase transitions (`Locked24h -> Watching -> Armed -> ExecutingMaker`).
    pub fn evaluate(
        &mut self,
        ts_ns: i64,
        w_op_e8: i128,
        g_cycle_e8: i128,
        n_red: usize,
        red_close_cost_e8: i128,
    ) -> CycleEvalAction {
        self.ensure_started(ts_ns);
        let prev_eval = self.last_eval_ts_ns;
        let start_ts = self.cycle_start_ts_ns.unwrap_or(ts_ns);
        let elapsed_ns = ts_ns.saturating_sub(start_ts).max(0);
        if self.variant == CycleFlushVariant::V3 && elapsed_ns >= LOCKED_24H_NS {
            self.advance_v3_ramp(start_ts, ts_ns, n_red);
        }
        self.accumulate_limbo(start_ts, prev_eval, ts_ns, g_cycle_e8, red_close_cost_e8);
        self.last_eval_ts_ns = Some(prev_eval.map_or(ts_ns, |pe| ts_ns.max(pe)));
        if self.phase == CyclePhase::ExecutingMaker {
            return CycleEvalAction::None;
        }
        if self.variant != CycleFlushVariant::V3 {
            return self.eval_v1_v2(ts_ns, elapsed_ns, w_op_e8, g_cycle_e8, red_close_cost_e8);
        }
        if self.phase == CyclePhase::Locked24h && elapsed_ns >= LOCKED_24H_NS {
            self.phase = CyclePhase::Watching;
        }
        if self.phase != CyclePhase::Armed {
            let early = self.phase == CyclePhase::Locked24h;
            let ok = if early {
                g_cycle_e8 >= v3_early_g_min_e8(w_op_e8)
                    && ratio_within_theta_bps(red_close_cost_e8, g_cycle_e8, THETA_V3_EARLY_BPS)
            } else {
                g_cycle_e8 >= g_min_e8(CycleFlushVariant::V3, w_op_e8)
                    && ratio_within_theta_e6(red_close_cost_e8, g_cycle_e8, self.theta_v3_e6)
            };
            if ok {
                if let Some(rb) = ratio_bps_ceil(red_close_cost_e8, g_cycle_e8) {
                    return self.arm_v3(ts_ns, rb, early);
                }
            }
            return CycleEvalAction::None;
        }
        self.eval_v3_armed(ts_ns, elapsed_ns, w_op_e8, g_cycle_e8, red_close_cost_e8)
    }

    /// Resets per-cycle state on completion, increments `cycles_completed`, preserves `limbo_ns`.
    pub fn complete_cycle(&mut self, ts_ns: i64) {
        self.cycle_start_ts_ns = Some(ts_ns);
        self.last_eval_ts_ns = Some(ts_ns);
        self.phase = CyclePhase::Locked24h;
        self.theta_v3_e6 = (THETA_V3_START_BPS as i128) * THETA_V3_UNIT_PER_BPS;
        self.last_v3_ramp_ts_ns = None;
        self.v3_cap_reached_ts_ns = None;
        self.exec_start_ts_ns = None;
        self.clear_arm_state();
        self.cycles_completed = self.cycles_completed.saturating_add(1);
    }

    /// Builds a read-only cycle-flush telemetry snapshot for the supplied cycle metrics.
    #[must_use]
    pub fn telemetry(
        &self,
        ts_ns: i64,
        w_op_e8: i128,
        vault_locked_e8: i128,
        g_cycle_e8: i128,
        n_red: usize,
        red_close_cost_e8: i128,
    ) -> CycleFlushTelemetry {
        let cycle_start_ts_ns = self.cycle_start_ts_ns.unwrap_or(ts_ns);
        let elapsed_ns = ts_ns.saturating_sub(cycle_start_ts_ns).max(0);
        let theta_bps = self.active_theta_bps(elapsed_ns);
        CycleFlushTelemetry {
            variant: self.variant,
            cycle_state: self.phase.as_str().to_owned(),
            cycle_start_ts_ns,
            cycle_elapsed_secs: (elapsed_ns as f64) / (NS_PER_SEC as f64),
            cycle_elapsed_h: (elapsed_ns as f64) / (NS_PER_HOUR as f64),
            cycle_realized_net_e8: g_cycle_e8,
            g_min_e8: self.current_g_min_e8(elapsed_ns, w_op_e8),
            red_positions_count: n_red,
            red_close_cost_e8,
            ratio_bps: ratio_bps_ceil(red_close_cost_e8, g_cycle_e8),
            ratio_pct: ratio_pct_f64(red_close_cost_e8, g_cycle_e8),
            theta_bps,
            theta_pct: theta_bps.map_or(0.0, |tb| (tb as f64) / 100.0),
            r_min_bps: self.r_min_bps,
            entry_freeze: self.entry_freeze,
            cycles_completed: self.cycles_completed,
            limbo_secs: (self.limbo_ns as f64) / (NS_PER_SEC as f64),
            limbo_hours: (self.limbo_ns as f64) / (NS_PER_HOUR as f64),
            vault_locked_e8,
            w_op_e8,
        }
    }

    fn eval_v1_v2(
        &mut self,
        ts_ns: i64,
        elapsed_ns: i64,
        w_op_e8: i128,
        g_cycle_e8: i128,
        red_close_cost_e8: i128,
    ) -> CycleEvalAction {
        if elapsed_ns < LOCKED_24H_NS {
            self.phase = CyclePhase::Locked24h;
            return CycleEvalAction::None;
        }
        self.phase = CyclePhase::Watching;
        if let Some(tb) = self.active_theta_bps(elapsed_ns) {
            if g_cycle_e8 >= g_min_e8(self.variant, w_op_e8)
                && ratio_within_theta_bps(red_close_cost_e8, g_cycle_e8, tb)
            {
                self.phase = CyclePhase::ExecutingMaker;
                self.entry_freeze = true;
                self.exec_start_ts_ns = Some(ts_ns);
                return CycleEvalAction::StartTakerExec;
            }
        }
        CycleEvalAction::None
    }

    const fn current_g_min_e8(&self, elapsed_ns: i64, w_op_e8: i128) -> i128 {
        match self.variant {
            CycleFlushVariant::V3 if elapsed_ns < LOCKED_24H_NS && self.early_armed => {
                v3_early_g_min_e8(w_op_e8)
            }
            _ => g_min_e8(self.variant, w_op_e8),
        }
    }

    fn advance_v3_ramp(&mut self, start_ts: i64, ts_ns: i64, n_red: usize) {
        let anchor = *self
            .last_v3_ramp_ts_ns
            .get_or_insert(start_ts.saturating_add(LOCKED_24H_NS));
        let mins = ts_ns.saturating_sub(anchor).max(0) / NS_PER_MIN;
        if mins <= 0 {
            return;
        }
        let cap_e6 = (THETA_CAP_BPS as i128) * THETA_V3_UNIT_PER_BPS;
        let step = v3_ramp_step_e6(n_red);
        if self.theta_v3_e6 < cap_e6 && step > 0 {
            let needed = (cap_e6.saturating_sub(self.theta_v3_e6) + step - 1) / step;
            if i128::from(mins) >= needed {
                self.theta_v3_e6 = cap_e6;
                let n_ns = (needed.min(i128::from(i64::MAX)) as i64).saturating_mul(NS_PER_MIN);
                let hit = anchor.saturating_add(n_ns).min(ts_ns);
                if self.v3_cap_reached_ts_ns.is_none() {
                    self.v3_cap_reached_ts_ns = Some(hit);
                }
            } else {
                self.theta_v3_e6 = self
                    .theta_v3_e6
                    .saturating_add(i128::from(mins).saturating_mul(step));
            }
        }
        self.last_v3_ramp_ts_ns = Some(anchor.saturating_add(mins.saturating_mul(NS_PER_MIN)));
    }

    fn accumulate_limbo(
        &mut self,
        start_ts: i64,
        prev: Option<i64>,
        ts_ns: i64,
        g_e8: i128,
        l_e8: i128,
    ) {
        if self.phase == CyclePhase::ExecutingMaker
            || l_e8 <= 0
            || ratio_within_theta_bps(l_e8, g_e8, THETA_CAP_BPS)
        {
            return;
        }
        let cap_ts = match self.variant {
            CycleFlushVariant::V1 => Some(start_ts.saturating_add(56 * NS_PER_HOUR)),
            CycleFlushVariant::V2 => Some(start_ts.saturating_add(49 * NS_PER_HOUR)),
            CycleFlushVariant::V3 => self.v3_cap_reached_ts_ns,
        };
        if let (Some(ct), Some(pe)) = (cap_ts, prev) {
            if ts_ns >= ct {
                let dt = ts_ns.saturating_sub(pe.max(ct)).max(0);
                self.limbo_ns = self.limbo_ns.saturating_add(i128::from(dt));
            }
        }
    }

    fn clear_arm_state(&mut self) {
        self.entry_freeze = false;
        self.early_armed = false;
        self.r_min_bps = None;
        self.r_stall_ref_bps = None;
        self.armed_since_ts_ns = None;
        self.last_r_min_ts_ns = None;
    }

    fn arm_v3(&mut self, ts_ns: i64, rb: i64, early: bool) -> CycleEvalAction {
        self.early_armed = early;
        self.entry_freeze = true;
        self.r_min_bps = Some(rb);
        self.r_stall_ref_bps = Some(rb);
        self.armed_since_ts_ns = Some(ts_ns);
        self.last_r_min_ts_ns = Some(ts_ns);
        if rb <= V3_CLEAN_BOOK_BPS {
            self.phase = CyclePhase::ExecutingMaker;
            self.exec_start_ts_ns = Some(ts_ns);
            CycleEvalAction::StartMakerExec
        } else {
            self.phase = CyclePhase::Armed;
            CycleEvalAction::EnterArmed
        }
    }

    fn eval_v3_armed(
        &mut self,
        ts_ns: i64,
        elapsed_ns: i64,
        w_op_e8: i128,
        g_e8: i128,
        l_e8: i128,
    ) -> CycleEvalAction {
        let active_tb = self
            .active_theta_bps(elapsed_ns)
            .unwrap_or(THETA_V3_START_BPS);
        let g_req = self.current_g_min_e8(elapsed_ns, w_op_e8);
        let Some(rb) = ratio_bps_ceil(l_e8, g_e8)
            .filter(|&r| g_e8 >= g_req && r <= active_tb.saturating_add(V3_DISARM_BUFFER_BPS))
        else {
            self.phase = if elapsed_ns < LOCKED_24H_NS {
                CyclePhase::Locked24h
            } else {
                CyclePhase::Watching
            };
            self.clear_arm_state();
            return CycleEvalAction::DisarmToWatch;
        };
        let r_min = self.r_min_bps.map_or(rb, |prev| prev.min(rb));
        self.r_min_bps = Some(r_min);
        if rb
            <= self
                .r_stall_ref_bps
                .unwrap_or(rb)
                .saturating_sub(V3_IMPROVE_BPS)
        {
            self.r_stall_ref_bps = Some(rb);
            self.last_r_min_ts_ns = Some(ts_ns);
        }
        let rebound = rb > r_min && rb >= active_tb.min(r_min.saturating_add(V3_REBOUND_BPS));
        let stall = ts_ns.saturating_sub(self.last_r_min_ts_ns.unwrap_or(ts_ns))
            >= V3_ARMED_TIMEOUT_NS
            || ts_ns.saturating_sub(self.armed_since_ts_ns.unwrap_or(ts_ns)) >= V3_ARMED_TIMEOUT_NS;
        if rebound || rb <= V3_CLEAN_BOOK_BPS || stall {
            self.phase = CyclePhase::ExecutingMaker;
            self.exec_start_ts_ns = Some(ts_ns);
            return CycleEvalAction::StartMakerExec;
        }
        CycleEvalAction::None
    }
}
