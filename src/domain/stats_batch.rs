use serde::{Deserialize, Serialize};

use crate::domain::error::DomainError;
use crate::domain::fees::FeeSchedule;
use crate::domain::stats::{
    compute_n_min, deflated_sharpe_ratio, evaluate_gate, holm_bonferroni_adjust, newey_west,
    t_crit_holm, welford_mean, GateVerdict, Moments4,
};

#[derive(Clone, Debug)]
pub struct HypothesisCellInput {
    pub hypothesis: String,
    pub horizon: String,
    pub returns_bps: Vec<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CellEvaluation {
    pub hypothesis: String,
    pub horizon: String,
    pub profile: String,
    pub is_binding: bool,
    pub n: usize,
    pub n_min: Option<u64>,
    pub mean_bps: Option<f64>,
    pub std_bps: Option<f64>,
    pub sr_hat: Option<f64>,
    pub t_nw: Option<f64>,
    pub t_crit: f64,
    pub p_holm: Option<f64>,
    pub dsr: Option<f64>,
    pub verdict: GateVerdict,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BatchSummary {
    pub sr_cross_std: Option<f64>,
    pub t_crit: f64,
    pub cells: Vec<CellEvaluation>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct FalsificationReport {
    pub track: String,
    pub events_processed: u64,
    pub m_hypotheses: usize,
    pub t_crit: f64,
    pub sr_cross_std_vip0: Option<f64>,
    pub sr_cross_std_diag: Option<f64>,
    pub vip0_cells: Vec<CellEvaluation>,
    pub diag_zero_cells: Vec<CellEvaluation>,
}

fn sample_std_positive(values: &[f64]) -> Option<f64> {
    let mean = (values.len() >= 2)
        .then(|| welford_mean(values).ok().flatten())
        .flatten()?;
    let var =
        values.iter().map(|&v| (v - mean) * (v - mean)).sum::<f64>() / ((values.len() - 1) as f64);
    (var.is_finite() && var > 0.0).then(|| var.sqrt())
}

pub fn evaluate_hypothesis_batch(
    cells: &[HypothesisCellInput],
    schedule: &FeeSchedule,
) -> Result<BatchSummary, DomainError> {
    let m_hyp = cells.len().max(1);
    let t_crit = t_crit_holm(m_hyp)?;
    let mut pre = Vec::with_capacity(cells.len());
    for cell in cells {
        pre.push((
            welford_mean(&cell.returns_bps)?,
            Moments4::compute(&cell.returns_bps)?,
            newey_west(&cell.returns_bps)?,
        ));
    }
    let valid_srs: Vec<f64> = pre
        .iter()
        .filter_map(|&(_, m, _)| m.map(|x| x.mean / x.std_dev).filter(|sr| sr.is_finite()))
        .collect();
    let p_entries: Vec<(usize, f64)> = pre
        .iter()
        .enumerate()
        .filter_map(|(i, &(_, _, nw))| nw.map(|r| (i, r.p_value_two_sided)))
        .collect();
    let sr_cross_std = sample_std_positive(&valid_srs);
    let adj_ps = holm_bonferroni_adjust(&p_entries.iter().map(|&(_, p)| p).collect::<Vec<_>>())?;

    let mut out_cells = Vec::with_capacity(cells.len());
    for (idx, cell) in cells.iter().enumerate() {
        let (n, (mean_opt, m_opt, nw)) = (cell.returns_bps.len(), pre[idx]);
        let t_nw = nw.map(|r| r.t_nw);
        let eff_std = sr_cross_std.unwrap_or_else(|| 1.0 / (n.max(1) as f64).sqrt());
        let (std_bps, sr_hat) = (m_opt.map(|m| m.std_dev), m_opt.map(|m| m.mean / m.std_dev));
        let n_min = m_opt.and_then(|m| compute_n_min(m.mean, m.std_dev, t_crit));
        let dsr = m_opt
            .map(|m| deflated_sharpe_ratio(&m, m_hyp, eff_std))
            .transpose()?
            .flatten();
        let verdict = evaluate_gate(
            n,
            mean_opt.unwrap_or(0.0),
            t_nw,
            t_crit,
            n_min,
            dsr,
            schedule.is_binding_for_verdict,
        );
        out_cells.push(CellEvaluation {
            hypothesis: cell.hypothesis.clone(),
            horizon: cell.horizon.clone(),
            profile: schedule.name.to_string(),
            is_binding: schedule.is_binding_for_verdict,
            n,
            n_min,
            mean_bps: mean_opt,
            std_bps,
            sr_hat,
            t_nw,
            t_crit,
            p_holm: None,
            dsr,
            verdict,
        });
    }
    for (&(cidx, _), adj_p) in p_entries.iter().zip(adj_ps) {
        out_cells[cidx].p_holm = Some(adj_p);
    }
    Ok(BatchSummary {
        sr_cross_std,
        t_crit,
        cells: out_cells,
    })
}
