use serde::{Deserialize, Serialize};

use crate::domain::error::DomainError;

/// Fixed-point 1e8 integer scale factor.
pub const SCALE_E8: i128 = 100_000_000;

/// Basis points per unit return (10,000 bps = 100%).
pub const BPS_PER_UNIT: f64 = 10_000.0;

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct PriceE8(i64);

impl PriceE8 {
    pub fn new(raw: i64) -> Result<Self, DomainError> {
        if raw <= 0 {
            return Err(DomainError::InvalidPrice(raw));
        }
        Ok(Self(raw))
    }

    #[must_use]
    pub const fn raw(self) -> i64 {
        self.0
    }

    #[must_use]
    pub fn as_f64(self) -> f64 {
        (self.0 as f64) / (SCALE_E8 as f64)
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct QtyE8(i64);

impl QtyE8 {
    pub fn new(raw: i64) -> Result<Self, DomainError> {
        if raw <= 0 {
            return Err(DomainError::InvalidQty(raw));
        }
        Ok(Self(raw))
    }

    #[must_use]
    pub const fn raw(self) -> i64 {
        self.0
    }

    #[must_use]
    pub fn as_f64(self) -> f64 {
        (self.0 as f64) / (SCALE_E8 as f64)
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct NotionalE8(i128);

impl NotionalE8 {
    pub fn new(raw: i128) -> Result<Self, DomainError> {
        if raw < 0 {
            return Err(DomainError::InvalidNotional(raw));
        }
        Ok(Self(raw))
    }

    pub fn from_price_qty(
        price: PriceE8,
        qty: QtyE8,
        min_notional_e8: i128,
    ) -> Result<Self, DomainError> {
        let prod = i128::from(price.raw())
            .checked_mul(i128::from(qty.raw()))
            .ok_or(DomainError::ArithmeticOverflow("notional_mul"))?;
        let notional_e8 = prod / SCALE_E8;
        if notional_e8 < min_notional_e8 {
            return Err(DomainError::DustNotional {
                notional_e8,
                min_notional_e8,
            });
        }
        Ok(Self(notional_e8))
    }

    #[must_use]
    pub const fn raw(self) -> i128 {
        self.0
    }
}

#[derive(Copy, Clone, Debug, PartialEq, PartialOrd, Serialize, Deserialize)]
pub struct Bps(f64);

impl Bps {
    pub const ZERO: Self = Self(0.0);

    pub fn new(val: f64) -> Result<Self, DomainError> {
        if !val.is_finite() {
            return Err(DomainError::NonFiniteBps);
        }
        Ok(Self(val))
    }

    #[must_use]
    pub const fn raw(self) -> f64 {
        self.0
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct TimestampNs(i64);

impl TimestampNs {
    pub fn new(ns: i64) -> Result<Self, DomainError> {
        if ns < 0 {
            return Err(DomainError::InvalidTimestamp(ns));
        }
        Ok(Self(ns))
    }

    #[must_use]
    pub const fn raw(self) -> i64 {
        self.0
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Side {
    Long,
    Short,
}

impl Side {
    #[must_use]
    pub const fn sign_f64(self) -> f64 {
        match self {
            Self::Long => 1.0,
            Self::Short => -1.0,
        }
    }

    #[must_use]
    pub const fn sign_i128(self) -> i128 {
        match self {
            Self::Long => 1,
            Self::Short => -1,
        }
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct SymbolId(pub u16);

#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct BookTop {
    bid: PriceE8,
    ask: PriceE8,
    bid_qty: QtyE8,
    ask_qty: QtyE8,
}

impl BookTop {
    pub fn new(
        bid: PriceE8,
        ask: PriceE8,
        bid_qty: QtyE8,
        ask_qty: QtyE8,
    ) -> Result<Self, DomainError> {
        if ask.raw() < bid.raw() {
            return Err(DomainError::CrossedBook {
                bid_e8: bid.raw(),
                ask_e8: ask.raw(),
            });
        }
        Ok(Self {
            bid,
            ask,
            bid_qty,
            ask_qty,
        })
    }

    #[must_use]
    pub const fn bid(self) -> PriceE8 {
        self.bid
    }

    #[must_use]
    pub const fn ask(self) -> PriceE8 {
        self.ask
    }

    #[must_use]
    pub const fn bid_qty(self) -> QtyE8 {
        self.bid_qty
    }

    #[must_use]
    pub const fn ask_qty(self) -> QtyE8 {
        self.ask_qty
    }

    #[must_use]
    pub fn mid_f64(self) -> f64 {
        0.5 * (self.bid.as_f64() + self.ask.as_f64())
    }

    #[must_use]
    pub fn spread_bps(self) -> f64 {
        let mid = self.mid_f64();
        if !mid.is_finite() || mid <= 0.0 {
            return 0.0;
        }
        let sp = ((self.ask.as_f64() - self.bid.as_f64()) / mid) * BPS_PER_UNIT;
        if sp.is_finite() {
            sp
        } else {
            0.0
        }
    }
}

pub use crate::domain::market_types::*;
