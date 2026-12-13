export interface DemoAccount {
  id: number;
  name: string;
  slug: string;
  api_key: string;
}

export interface Campaign {
  id: number;
  advertiser_id: number;
  external_id: string;
  name: string;
  channel: string;
  status: string;
  daily_budget: number;
  target_cpa: number;
  baseline_ctr: number;
  latest_spend: number;
  latest_cumulative_spend: number;
  latest_ctr: number;
  latest_cpa: number;
  pacing_ratio: number;
  last_updated: string | null;
}

export interface PacingPoint {
  hour_utc: number;
  timestamp: string;
  actual_cumulative_spend: number;
  ideal_cumulative_spend: number;
  daily_budget: number;
}

export interface PacingOverview {
  advertiser_id: number;
  total_daily_budget: number;
  total_actual_spend: number;
  pacing_ratio: number;
  points: PacingPoint[];
}

export interface RuleConditions {
  logic: 'AND' | 'OR';
  budget_pacing_gt?: {
    threshold: number;
    before_hour_utc?: number | null;
  };
  cpa_gt_target_mult?: {
    multiplier: number;
  };
  ctr_drop_pct?: {
    drop_pct: number;
    lookback_hours: number;
  };
}

export interface AlertRule {
  id: number;
  advertiser_id: number;
  name: string;
  description: string;
  severity: 'info' | 'warning' | 'critical';
  is_active: boolean;
  conditions: RuleConditions;
  recommended_action: string;
  created_at: string;
  updated_at: string;
}

export interface AlertRulePayload {
  name: string;
  description: string;
  severity: 'info' | 'warning' | 'critical';
  is_active: boolean;
  conditions: RuleConditions;
  recommended_action: string;
}

export interface AlertItem {
  id: number;
  advertiser_id: number;
  campaign_id: number;
  campaign_name: string | null;
  rule_id: number;
  rule_name: string | null;
  severity: 'info' | 'warning' | 'critical';
  status: 'open' | 'acknowledged' | 'resolved';
  metric_snapshot: Record<string, number | string>;
  message: string;
  recommended_action: string;
  webhook_dispatched: boolean;
  triggered_at: string;
}
