use std::fs;
use std::path::{Path, PathBuf};

use serde_json::Value;

use crate::application::ablation_manual_state::{ManualCmdDedupRing, MANUAL_POLL_INTERVAL_NS};
use crate::application::ablation_operator_ctrl::MAX_MANUAL_TARGET_BPS;
use crate::domain::error::DomainError;
use crate::domain::signals::ablation_types::{ArmId, CapitalTier};
use crate::domain::types::Side;

pub struct ManualCommandProcessor {
    pub(crate) cmd_dir: PathBuf,
    pub(crate) dedup: ManualCmdDedupRing,
    next_poll_ns: i64,
    pub acks_count: u64,
    pub rejected_count: u64,
    pub io_cleanup_errors: u64,
}

impl ManualCommandProcessor {
    pub fn open(dir: &Path) -> Result<Self, DomainError> {
        fs::create_dir_all(dir)
            .map_err(|e| DomainError::Io(format!("mkdir {}: {e}", dir.display())))?;
        Ok(Self {
            cmd_dir: dir.to_path_buf(),
            dedup: ManualCmdDedupRing::new(),
            next_poll_ns: 0,
            acks_count: 0,
            rejected_count: 0,
            io_cleanup_errors: 0,
        })
    }

    pub fn due(&mut self, ts_ns: i64) -> bool {
        if ts_ns <= 0 || ts_ns < self.next_poll_ns {
            return false;
        }
        self.next_poll_ns = ts_ns.saturating_add(MANUAL_POLL_INTERVAL_NS);
        true
    }

    pub(crate) fn list_cmd_files(&mut self) -> Vec<PathBuf> {
        let rd = match fs::read_dir(&self.cmd_dir) {
            Ok(r) => r,
            Err(e) => {
                if e.kind() != std::io::ErrorKind::NotFound {
                    self.io_cleanup_errors = self.io_cleanup_errors.saturating_add(1);
                    eprintln!("warn: read_dir {} failed: {e}", self.cmd_dir.display());
                }
                return Vec::new();
            }
        };
        let mut files: Vec<PathBuf> = rd
            .filter_map(Result::ok)
            .map(|e| e.path())
            .filter(|p| {
                let n = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
                p.is_file()
                    && !n.starts_with('.')
                    && p.extension().and_then(|s| s.to_str()) == Some("json")
            })
            .collect();
        files.sort();
        files
    }

    pub(crate) fn remove_cmd_file(&mut self, path: &Path) {
        if let Err(e) = fs::remove_file(path) {
            if e.kind() != std::io::ErrorKind::NotFound {
                self.io_cleanup_errors = self.io_cleanup_errors.saturating_add(1);
                eprintln!("warn: remove_file {} failed: {e}", path.display());
            }
        }
    }
}

#[derive(Debug)]
pub(crate) enum ManualAction {
    PositionClose {
        symbol: String,
        side: Side,
        trade_id: Option<u64>,
    },
    CycleFlush,
    SetManualTarget {
        target_bps: u32,
    },
}

#[derive(Debug)]
pub(crate) enum ParsedOperatorCmd {
    Manual(ParsedManualCmd),
    GlobalDrain {
        cmd_id: String,
        dedup_key: u64,
        enabled: bool,
    },
}

#[derive(Debug)]
pub(crate) struct ParsedManualCmd {
    pub cmd_id: String,
    pub dedup_key: u64,
    pub arm: String,
    pub arm_id: ArmId,
    pub tier: CapitalTier,
    pub action_label: String,
    pub action: ManualAction,
}

#[derive(Debug)]
pub(crate) struct RejectMeta {
    pub cmd_id: String,
    pub requested_arm: String,
    pub tier: Option<String>,
    pub action: String,
    pub symbol: Option<String>,
    pub side: Option<String>,
    pub reason: &'static str,
}

impl RejectMeta {
    pub fn malformed(reason: &'static str) -> Self {
        Self::for_tier(
            "unknown".into(),
            "unknown".into(),
            None,
            "unknown".into(),
            reason,
        )
    }

    pub fn for_tier(
        cmd_id: String,
        requested_arm: String,
        tier: Option<String>,
        action: String,
        reason: &'static str,
    ) -> Self {
        Self {
            cmd_id,
            requested_arm,
            tier,
            action,
            symbol: None,
            side: None,
            reason,
        }
    }

    pub fn dup(cmd_id: String, arm: String, tier: Option<String>, action: String) -> Self {
        Self::for_tier(cmd_id, arm, tier, action, "duplicate_cmd_id")
    }

    pub fn for_pos(
        cmd_id: String,
        arm: ArmId,
        tier: CapitalTier,
        symbol: String,
        side: Side,
        reason: &'static str,
    ) -> Self {
        Self {
            cmd_id,
            requested_arm: format!("{arm:?}"),
            tier: Some(tier.label()),
            action: "ManualPositionClose".into(),
            symbol: Some(symbol),
            side: Some(format!("{side:?}")),
            reason,
        }
    }
}

fn fnv1a_u64(bytes: &[u8]) -> u64 {
    let mut h: u64 = 0xcbf29ce484222325;
    for &b in bytes {
        h ^= u64::from(b);
        h = h.wrapping_mul(0x100000001b3);
    }
    h.max(1)
}

fn parse_cmd_id(val: &Value) -> Option<(String, u64)> {
    let raw = val.as_object()?.get("cmd_id")?;
    let s = match raw {
        Value::String(st) if !st.trim().is_empty() => st.trim().to_owned(),
        Value::Number(n) => n.as_u64().filter(|&u| u > 0)?.to_string(),
        _ => return None,
    };
    let key = s
        .parse::<u64>()
        .ok()
        .filter(|&u| u > 0)
        .unwrap_or_else(|| fnv1a_u64(s.as_bytes()));
    Some((s, key))
}

fn parse_tier_str(raw: &str) -> Option<CapitalTier> {
    let cleaned = raw.trim().strip_prefix("Tier").unwrap_or(raw.trim());
    let usd = cleaned.parse::<u64>().ok().filter(|&u| u >= 10)?;
    Some(CapitalTier::from_usd(usd))
}

fn parse_side_str(raw: &str) -> Option<Side> {
    if raw.eq_ignore_ascii_case("Long") {
        Some(Side::Long)
    } else if raw.eq_ignore_ascii_case("Short") {
        Some(Side::Short)
    } else {
        None
    }
}

fn str_field(obj: &serde_json::Map<String, Value>, k: &str) -> Option<String> {
    obj.get(k)
        .and_then(Value::as_str)
        .map(|s| s.trim().to_owned())
        .filter(|s| !s.is_empty())
}

pub(crate) fn parse_command_value(val: &Value) -> Result<ParsedOperatorCmd, Box<RejectMeta>> {
    let Some(obj) = val.as_object() else {
        return Err(Box::new(RejectMeta::malformed("json_not_object")));
    };
    let Some((cmd_id, dedup_key)) = parse_cmd_id(val) else {
        return Err(Box::new(RejectMeta::malformed("invalid_or_missing_cmd_id")));
    };
    let arm = str_field(obj, "arm").unwrap_or_else(|| "missing".into());
    let tier_s = str_field(obj, "tier");
    let action_raw = str_field(obj, "op")
        .or_else(|| str_field(obj, "action"))
        .or_else(|| str_field(obj, "kind"))
        .unwrap_or_else(|| "unknown".into());
    if matches!(action_raw.as_str(), "SetGlobalDrain" | "set_global_drain") {
        let Some(enabled) = obj.get("enabled").and_then(Value::as_bool) else {
            return Err(Box::new(RejectMeta::for_tier(
                cmd_id,
                "SYSTEM".into(),
                None,
                "SetGlobalDrain".into(),
                "invalid_enabled_bool",
            )));
        };
        return Ok(ParsedOperatorCmd::GlobalDrain {
            cmd_id,
            dedup_key,
            enabled,
        });
    }
    let (symbol, side_raw) = (str_field(obj, "symbol"), str_field(obj, "side"));
    let mk = |reason| {
        Box::new(RejectMeta {
            cmd_id: cmd_id.clone(),
            requested_arm: arm.clone(),
            tier: tier_s.clone(),
            action: action_raw.clone(),
            symbol: symbol.clone(),
            side: side_raw.clone(),
            reason,
        })
    };
    let Some(arm_id) = ArmId::from_manual_name(&arm) else {
        return Err(mk("arm_not_manual"));
    };
    let Some(tier) = tier_s.as_deref().and_then(parse_tier_str) else {
        return Err(mk("invalid_tier"));
    };
    let (action_label, action) = match action_raw.as_str() {
        "SetManualTarget" | "set_target" => {
            let Some(raw_bps) = obj.get("target_bps").and_then(Value::as_u64) else {
                return Err(mk("invalid_target_bps"));
            };
            let Some(target_bps) = u32::try_from(raw_bps)
                .ok()
                .filter(|&b| b <= MAX_MANUAL_TARGET_BPS)
            else {
                return Err(mk("target_bps_out_of_range"));
            };
            (
                "SetManualTarget",
                ManualAction::SetManualTarget { target_bps },
            )
        }
        "ManualCycleFlush" | "close_cycle" => ("ManualCycleFlush", ManualAction::CycleFlush),
        "ManualPositionClose" | "close_position" => {
            let Some(sym) = symbol.clone() else {
                return Err(mk("missing_symbol"));
            };
            let Some(side) = side_raw.as_deref().and_then(parse_side_str) else {
                return Err(mk("invalid_side"));
            };
            let trade_id = obj.get("trade_id").and_then(Value::as_u64);
            (
                "ManualPositionClose",
                ManualAction::PositionClose {
                    symbol: sym,
                    side,
                    trade_id,
                },
            )
        }
        _ => return Err(mk("invalid_action")),
    };
    Ok(ParsedOperatorCmd::Manual(ParsedManualCmd {
        cmd_id,
        dedup_key,
        arm,
        arm_id,
        tier,
        action_label: action_label.into(),
        action,
    }))
}
