use crate::domain::signals::ablation_signals_bg05::fin;
use crate::domain::types::Side;

pub const BASELINE_TAU_SEC: f64 = 120.0;
pub const HAWKES_BETA: f64 = 2.0;
pub const HAWKES_ALPHA: f64 = 1.0;

#[derive(Copy, Clone, Debug, Default, PartialEq)]
pub struct CausalHawkesState {
    pub m_base: f64,
    pub i_base: f64,
    pub mu_hat: f64,
    pub r_exc: f64,
    pub r_signed: f64,
    pub eta_t: f64,
    pub deta_dt: f64,
    pub last_trade_ns: Option<i64>,
}

impl CausalHawkesState {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn on_trade(&mut self, t: i64, side: Side) {
        let dt = t.saturating_sub(self.last_trade_ns.unwrap_or(t)).max(0) as f64 * 1e-9;
        let (db, de) = ((-dt / BASELINE_TAU_SEC).exp(), (-HAWKES_BETA * dt).exp());
        self.m_base = self.m_base * db + 1.0;
        self.i_base = self.i_base * db + BASELINE_TAU_SEC * (1.0 - db);
        self.mu_hat = (self.m_base / self.i_base.max(1.0)).max(1e-6);
        self.r_exc = self.r_exc * de + 1.0;
        self.r_signed = self.r_signed * de + side.sign_f64();
        let a = HAWKES_ALPHA * self.r_exc;
        let eta = fin(a / (self.mu_hat + a)).clamp(0.0, 1.0);
        self.deta_dt = fin((eta - self.eta_t) / if dt > 0.0 { dt } else { 1.0 });
        self.eta_t = eta;
        self.last_trade_ns = Some(self.last_trade_ns.map_or(t, |p| p.max(t)));
    }

    pub fn snapshot_at(&self, now: i64) -> (f64, f64, f64) {
        let Some(l) = self.last_trade_ns.filter(|&l| now > l) else {
            return (self.eta_t, self.deta_dt, self.r_signed);
        };
        let el = now.saturating_sub(l);
        let dec = (-HAWKES_BETA * (el as f64 * 1e-9)).exp();
        let a = HAWKES_ALPHA * self.r_exc * dec;
        let eta = fin(a / (self.mu_hat.max(1e-6) + a)).clamp(0.0, 1.0);
        let de = [self.deta_dt, -HAWKES_BETA * eta * (1.0 - eta)][usize::from(el >= 50_000_000)];
        (eta, de, fin(self.r_signed * dec))
    }
}
