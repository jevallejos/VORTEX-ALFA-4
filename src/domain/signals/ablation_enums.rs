use std::fmt;

use serde::{Deserialize, Serialize};

use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{CLIP_DEN, CLIP_NUM};
use crate::domain::types::SCALE_E8;

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum ArmId {
    M3Ref,
    M3CycleV2,
    M3TargetV3,
    M3Target01,
    M3Manual,
    M5HeavyRef,
    M5HeavyCycleV2,
    M5HeavyTargetV3,
    M5HeavyTarget01,
    M5Manual,
    M4Ref,
    M4FortressV3,
    M4TargetV3,
    M4TargetV4,
    M4Target01,
    M4Manual,
}

impl ArmId {
    pub const COUNT: usize = 16;

    pub const ALL: [Self; Self::COUNT] = [
        Self::M3Ref,
        Self::M3CycleV2,
        Self::M3TargetV3,
        Self::M3Target01,
        Self::M3Manual,
        Self::M5HeavyRef,
        Self::M5HeavyCycleV2,
        Self::M5HeavyTargetV3,
        Self::M5HeavyTarget01,
        Self::M5Manual,
        Self::M4Ref,
        Self::M4FortressV3,
        Self::M4TargetV3,
        Self::M4TargetV4,
        Self::M4Target01,
        Self::M4Manual,
    ];

    pub const MANUAL_COUNT: usize = 3;

    pub const MANUAL_ALL: [Self; Self::MANUAL_COUNT] =
        [Self::M3Manual, Self::M5Manual, Self::M4Manual];

    #[must_use]
    pub const fn as_str(self) -> &'static str {
        [
            "M3_REF",
            "M3_CYCLE_V2",
            "M3_TARGET_V3",
            "M3_TARGET_01",
            "M3_MANUAL",
            "M5_HEAVY_REF",
            "M5_HEAVY_CYCLE_V2",
            "M5_HEAVY_TARGET_V3",
            "M5_HEAVY_TARGET_01",
            "M5_MANUAL",
            "M4_REF",
            "M4_FORTRESS_V3",
            "M4_TARGET_V3",
            "M4_TARGET_V4",
            "M4_TARGET_01",
            "M4_MANUAL",
        ][self as usize]
    }

    #[must_use]
    pub const fn is_manual(self) -> bool {
        matches!(self, Self::M3Manual | Self::M5Manual | Self::M4Manual)
    }

    #[must_use]
    pub const fn manual_slot(self) -> Option<usize> {
        match self {
            Self::M3Manual => Some(0),
            Self::M5Manual => Some(1),
            Self::M4Manual => Some(2),
            _ => None,
        }
    }

    #[must_use]
    pub fn from_manual_name(name: &str) -> Option<Self> {
        match name {
            "M3Manual" => Some(Self::M3Manual),
            "M5Manual" => Some(Self::M5Manual),
            "M4Manual" => Some(Self::M4Manual),
            _ => None,
        }
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum VetoLayer {
    Oracle,
    Hawkes,
    Friction,
    VolCap,
    StormShield,
    DirDrift,
    BtcGuard,
    SlotCap,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum QueueAbortReason {
    OracleToxic,
    AdverseQueueDepletion,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum ExitReason {
    TakeProfitSv,
    SprtAbort,
    DynamicStop,
    Timeout180s,
    TrailingMfe,
    PruneAntiStub,
    PruneEmergency,
    IsolatedLiquidation,
    EndOfStreamMtm,
    CycleFlushV2,
    CycleTargetFlush,
    ManualPositionClose,
    ManualCycleFlush,
}

#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct VetoCounts {
    pub oracle: u64,
    pub hawkes: u64,
    pub friction: u64,
    #[serde(default)]
    pub vol_cap: u64,
    #[serde(default)]
    pub storm_shield: u64,
    #[serde(default)]
    pub dir_drift: u64,
    pub btc_guard: u64,
    pub slot_cap: u64,
    pub imbalance_penalty: u64,
}

impl VetoCounts {
    pub fn increment(&mut self, layer: VetoLayer) {
        match layer {
            VetoLayer::Oracle => self.oracle += 1,
            VetoLayer::Hawkes => self.hawkes += 1,
            VetoLayer::Friction => self.friction += 1,
            VetoLayer::VolCap => self.vol_cap += 1,
            VetoLayer::StormShield => self.storm_shield += 1,
            VetoLayer::DirDrift => self.dir_drift += 1,
            VetoLayer::BtcGuard => self.btc_guard += 1,
            VetoLayer::SlotCap => self.slot_cap += 1,
        }
    }

    #[must_use]
    pub const fn total(&self) -> u64 {
        self.oracle
            + self.hawkes
            + self.friction
            + self.vol_cap
            + self.storm_shield
            + self.dir_drift
            + self.btc_guard
            + self.slot_cap
    }
}

#[derive(Copy, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(into = "String", try_from = "String")]
pub struct CapitalTier(i128);
impl CapitalTier {
    pub const ALL: [Self; 4] = [
        Self::tier100(),
        Self::tier200(),
        Self::tier1000(),
        Self::tier2000(),
    ];
    pub const fn tier100() -> Self {
        Self(100 * SCALE_E8)
    }
    pub const fn tier200() -> Self {
        Self(200 * SCALE_E8)
    }
    pub const fn tier1000() -> Self {
        Self(1000 * SCALE_E8)
    }
    pub const fn tier2000() -> Self {
        Self(2000 * SCALE_E8)
    }
    pub const fn from_usd(usd: u64) -> Self {
        Self((usd as i128) * SCALE_E8)
    }
    pub const fn initial_wallet_e8(self) -> i128 {
        self.0
    }
    pub const fn target_clip_e8(self) -> i128 {
        self.0.saturating_mul(CLIP_NUM) / CLIP_DEN
    }
    pub fn label(self) -> String {
        match self.0 {
            v if v > 0 && v % SCALE_E8 == 0 => format!("Tier{}", v / SCALE_E8),
            v => format!("TierE8_{v}"),
        }
    }
    pub fn parse_tiers_csv(csv: &str) -> Result<Vec<Self>, DomainError> {
        let mut out = Vec::new();
        for tok in csv.split(',').map(str::trim) {
            let err = || DomainError::Cli(format!("invalid tier '{tok}' (int >= 10)"));
            let tier = Self::from_usd(
                tok.parse::<u64>()
                    .ok()
                    .filter(|&u| u >= 10)
                    .ok_or_else(err)?,
            );
            if out.contains(&tier) {
                return Err(DomainError::Cli(format!("duplicate tier '{tok}'")));
            }
            out.push(tier);
        }
        if out.is_empty() || out.len() > 10 {
            return Err(DomainError::Cli("--tiers accepts 1..=10 tiers".into()));
        }
        Ok(out)
    }
}
impl fmt::Display for CapitalTier {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.label())
    }
}
impl fmt::Debug for CapitalTier {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}
impl From<CapitalTier> for String {
    fn from(t: CapitalTier) -> Self {
        t.label()
    }
}
impl TryFrom<String> for CapitalTier {
    type Error = String;
    fn try_from(s: String) -> Result<Self, Self::Error> {
        let raw = s.strip_prefix("Tier").unwrap_or(&s);
        let u = raw.parse::<u64>().ok().filter(|&n| n >= 1);
        u.map(Self::from_usd)
            .ok_or_else(|| format!("invalid CapitalTier '{s}'"))
    }
}

struct I128Visitor;

impl serde::de::Visitor<'_> for I128Visitor {
    type Value = i128;

    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("integer for i128")
    }

    fn visit_i64<E: serde::de::Error>(self, v: i64) -> Result<i128, E> {
        Ok(i128::from(v))
    }

    fn visit_u64<E: serde::de::Error>(self, v: u64) -> Result<i128, E> {
        Ok(i128::from(v))
    }

    fn visit_i128<E: serde::de::Error>(self, v: i128) -> Result<i128, E> {
        Ok(v)
    }

    fn visit_u128<E: serde::de::Error>(self, v: u128) -> Result<i128, E> {
        i128::try_from(v).map_err(|_| E::custom("u128 out of i128 range"))
    }
}

pub(crate) fn de_i128<'de, D: serde::Deserializer<'de>>(d: D) -> Result<i128, D::Error> {
    d.deserialize_any(I128Visitor)
}

struct OptI128Visitor;

impl<'de> serde::de::Visitor<'de> for OptI128Visitor {
    type Value = Option<i128>;

    fn expecting(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("optional integer for i128")
    }

    fn visit_none<E: serde::de::Error>(self) -> Result<Option<i128>, E> {
        Ok(None)
    }

    fn visit_unit<E: serde::de::Error>(self) -> Result<Option<i128>, E> {
        Ok(None)
    }

    fn visit_some<D: serde::Deserializer<'de>>(self, d: D) -> Result<Option<i128>, D::Error> {
        de_i128(d).map(Some)
    }
}

pub(crate) fn de_opt_i128<'de, D: serde::Deserializer<'de>>(
    d: D,
) -> Result<Option<i128>, D::Error> {
    d.deserialize_option(OptI128Visitor)
}
