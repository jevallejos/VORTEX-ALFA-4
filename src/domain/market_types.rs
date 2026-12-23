use serde::{Deserialize, Serialize};

use crate::domain::error::DomainError;
use crate::domain::types::{BookTop, Bps, PriceE8, QtyE8, Side, SymbolId, TimestampNs};

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum FundingTimestampSemantics {
    #[default]
    BarOpenSettlement,
    BarCloseSettlement,
}

#[derive(Copy, Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Candle {
    pub symbol_id: SymbolId,
    pub open_ts_ns: TimestampNs,
    pub open: PriceE8,
    pub high: PriceE8,
    pub low: PriceE8,
    pub close: PriceE8,
    pub volume: f64,
    pub funding_rate_bps: Bps,
}

impl Candle {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        symbol_id: SymbolId,
        open_ts_ns: TimestampNs,
        open: PriceE8,
        high: PriceE8,
        low: PriceE8,
        close: PriceE8,
        volume: f64,
        funding_rate_bps: Bps,
    ) -> Result<Self, DomainError> {
        let max_oc = open.raw().max(close.raw());
        let min_oc = open.raw().min(close.raw());
        if high.raw() < max_oc || low.raw() > min_oc {
            return Err(DomainError::InvalidCandle(format!(
                "OHLC bounds violated: O={}, H={}, L={}, C={}",
                open.raw(),
                high.raw(),
                low.raw(),
                close.raw()
            )));
        }
        if !volume.is_finite() || volume < 0.0 {
            return Err(DomainError::InvalidCandle(format!(
                "invalid volume: {volume}"
            )));
        }
        Ok(Self {
            symbol_id,
            open_ts_ns,
            open,
            high,
            low,
            close,
            volume,
            funding_rate_bps,
        })
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum TapeEventKind {
    BookSnapshot,
    Trade,
    TickerMeta,
    Liquidation,
}

#[derive(Copy, Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct TapeEvent {
    pub symbol_id: SymbolId,
    pub ts_ns: TimestampNs,
    pub kind: TapeEventKind,
    pub side: Side,
    pub book: BookTop,
    pub trade_price: Option<PriceE8>,
    pub trade_qty: Option<QtyE8>,
    pub l1_to_l5_notional: f64,
    pub binance_mid: Option<PriceE8>,
}

impl TapeEvent {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        symbol_id: SymbolId,
        ts_ns: TimestampNs,
        kind: TapeEventKind,
        side: Side,
        book: BookTop,
        trade_price: Option<PriceE8>,
        trade_qty: Option<QtyE8>,
        l1_to_l5_notional: f64,
        binance_mid: Option<PriceE8>,
    ) -> Result<Self, DomainError> {
        if !l1_to_l5_notional.is_finite() || l1_to_l5_notional < 0.0 {
            return Err(DomainError::NonFiniteValue("l1_to_l5_notional"));
        }
        Ok(Self {
            symbol_id,
            ts_ns,
            kind,
            side,
            book,
            trade_price,
            trade_qty,
            l1_to_l5_notional,
            binance_mid,
        })
    }

    #[must_use]
    pub fn event_notional(&self) -> f64 {
        match (self.trade_price, self.trade_qty) {
            (Some(px), Some(qty)) => px.as_f64() * qty.as_f64(),
            _ => 0.0,
        }
    }
}
