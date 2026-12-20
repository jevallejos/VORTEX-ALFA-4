use std::cmp::Ordering;

use serde::{Deserialize, Serialize};

use crate::domain::signals::ablation_types::ExitReason;
use crate::domain::types::Side;

#[derive(Copy, Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum OrderIntent {
    Entry,
    Exit { reason: ExitReason, tranche_idx: u8 },
}
/// Order request (`Side::Long` = BUY, `Side::Short` = SELL).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderRequest {
    pub symbol: String,
    pub side: Side,
    pub price_e8: i64,
    pub qty_e8: i64,
    pub post_only: bool,
    pub intent: OrderIntent,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RestingOrder {
    pub order_id: u64,
    pub symbol: String,
    pub side: Side,
    pub price_e8: i64,
    pub qty_e8: i64,
    pub rem_qty_e8: i64,
    pub q_ahead_e8: i64,
    pub q_init_e8: i64,
    pub placed_ns: i64,
    pub post_only: bool,
    pub intent: OrderIntent,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct FillReport {
    pub order_id: u64,
    pub symbol: String,
    pub side: Side,
    pub price_e8: i64,
    pub qty_e8: i64,
    pub is_taker: bool,
    pub fill_recv_ns: i64,
    pub fill_exch_ns: i64,
    pub intent: OrderIntent,
    #[serde(default)]
    pub queue_wait_ms: u32,
}
/// Wire action (`TakerClose.side`: `Short` closes `Long` at bid, `Long` closes `Short` at ask).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WireAction {
    Place(OrderRequest),
    Cancel {
        order_id: u64,
    },
    Amend {
        order_id: u64,
        new_price_e8: i64,
        new_qty_e8: i64,
    },
    TakerClose {
        symbol: String,
        side: Side,
        qty_e8: i64,
        reason: ExitReason,
        tranche_idx: u8,
    },
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct InFlightCmd {
    pub seq: u64,
    pub release_recv_ns: i64,
    pub release_exch_ns: i64,
    pub action: WireAction,
}
#[derive(Clone, Debug, PartialEq, Eq, Default, Serialize, Deserialize)]
pub struct SymbolBookSnapshot {
    pub bid_e8: i64,
    pub ask_e8: i64,
    pub bid_qty_e8: i64,
    pub ask_qty_e8: i64,
    pub bids: Vec<[i64; 2]>,
    pub asks: Vec<[i64; 2]>,
}
pub(crate) fn b_cross(b: &SymbolBookSnapshot, s: Side, px: i64) -> bool {
    (s == Side::Long && b.ask_e8 > 0 && px >= b.ask_e8)
        || (s == Side::Short && b.bid_e8 > 0 && px <= b.bid_e8)
}
pub(crate) fn depths(b: &SymbolBookSnapshot, s: Side, px: i64) -> (i64, Option<i64>) {
    let (bbo, bq, lvls, ord) = match s {
        Side::Long => (b.bid_e8, b.bid_qty_e8.max(0), &b.bids, Ordering::Greater),
        Side::Short => (b.ask_e8, b.ask_qty_e8.max(0), &b.asks, Ordering::Less),
    };
    let mut s128 = 0i128;
    lvls.iter()
        .filter(|x| x[0] == px || x[0].cmp(&px) == ord)
        .for_each(|x| s128 += i128::from(x[1].max(0)));
    let ahead = [s128.min(i128::from(i64::MAX)) as i64, bq][usize::from(lvls.is_empty())];
    match px.cmp(&bbo) {
        c if c == ord => (0, Some(0)),
        Ordering::Equal => (bq, Some(bq)),
        _ => (ahead, lvls.iter().find(|x| x[0] == px).map(|x| x[1].max(0))),
    }
}
pub(crate) fn f_rep(
    a: (u64, String, Side, i64, i64),
    b: (bool, i64, i64, OrderIntent, i64),
) -> FillReport {
    let w = (b.1.saturating_sub(b.4).max(0) / 1_000_000).min(i64::from(u32::MAX)) as u32;
    FillReport {
        order_id: a.0,
        symbol: a.1,
        side: a.2,
        price_e8: a.3,
        qty_e8: a.4,
        is_taker: b.0,
        fill_recv_ns: b.1,
        fill_exch_ns: b.2,
        intent: b.3,
        queue_wait_ms: w * u32::from(!b.0),
    }
}
