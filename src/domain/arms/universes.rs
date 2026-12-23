use std::collections::BTreeSet;

use crate::domain::arms::SymbolMask;
pub use crate::domain::signals::ablation_types::InstrumentSpecE8 as SymbolSpec;

/// Dedicated global oracle symbol (`BTCUSDT`), never operable by any arm.
pub const ORACLE_SYMBOL: &str = "BTCUSDT";

/// V4.3 11-pair M3 operable universe (expels `PENDLEUSDT`, sorted alphabetically).
pub const M3_11: [&str; 11] = [
    "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT",
    "UNIUSDT", "XLMUSDT", "XRPUSDT",
];

/// V4.3 6-pair heavy expansion added to `M3_11` to form `M5_HEAVY_17`.
pub const M5_HEAVY_EXTRA_6: [&str; 6] = [
    "AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT", "OPUSDT",
];

/// V4.3 17-pair M5_HEAVY operable universe (`M3_11` + `M5_HEAVY_EXTRA_6`), excluding `ORACLE_SYMBOL`.
pub const M5_HEAVY_17: [&str; 17] = [
    "ADAUSDT", "AVAXUSDT", "DOGEUSDT", "DOTUSDT", "LINKUSDT", "NEARUSDT", "SOLUSDT", "SUIUSDT",
    "UNIUSDT", "XLMUSDT", "XRPUSDT", "AAVEUSDT", "LTCUSDT", "INJUSDT", "HBARUSDT", "APTUSDT",
    "OPUSDT",
];

/// Ex-ante 5-gate Bybit-liquidity Extra-6 universe frozen at `2026-12-10T00:50:03Z`.
pub const EXTRA_6: [&str; 6] = [
    "EDENUSDT",
    "ENAUSDT",
    "STRKUSDT",
    "1000PEPEUSDT",
    "AAVEUSDT",
    "ALGOUSDT",
];

/// Frozen 18-pair M4 longitudinal control universe (`UNIVERSE_18`), retaining `PENDLEUSDT`.
pub const UNIVERSE_18: [&str; 18] = [
    "ADAUSDT",
    "AVAXUSDT",
    "DOGEUSDT",
    "DOTUSDT",
    "LINKUSDT",
    "NEARUSDT",
    "PENDLEUSDT",
    "SOLUSDT",
    "SUIUSDT",
    "UNIUSDT",
    "XLMUSDT",
    "XRPUSDT",
    "EDENUSDT",
    "ENAUSDT",
    "STRKUSDT",
    "1000PEPEUSDT",
    "AAVEUSDT",
    "ALGOUSDT",
];

/// Returns the sorted, deduplicated union of all V4.3 operable universes (23 pairs), excluding `ORACLE_SYMBOL`.
#[must_use]
pub fn all_v43_tradeable_union() -> Vec<&'static str> {
    M3_11
        .iter()
        .chain(M5_HEAVY_17.iter())
        .chain(UNIVERSE_18.iter())
        .copied()
        .filter(|&s| s != ORACLE_SYMBOL)
        .collect::<BTreeSet<_>>()
        .into_iter()
        .collect()
}

/// Returns `true` iff `symbol` is permitted by `allowed` and is never `ORACLE_SYMBOL`.
#[must_use]
pub(crate) fn is_symbol_allowed(symbol: &str, allowed: &[&str]) -> bool {
    symbol != ORACLE_SYMBOL && allowed.contains(&symbol)
}

/// Builds a per-arm `SymbolMask` over registered `specs` indices, strictly excluding `ORACLE_SYMBOL`.
#[must_use]
pub fn build_mask_for_list(specs: &[SymbolSpec], allowed: &[&str]) -> SymbolMask {
    let mut mask = SymbolMask::EMPTY;
    for (idx, spec) in specs.iter().enumerate() {
        if is_symbol_allowed(spec.symbol.as_str(), allowed) {
            mask = mask.with_index(idx);
        }
    }
    mask
}
