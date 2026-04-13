export interface Order {
  order_id: string;
  patient_id: string;
  order_type: string;
  drugs_or_items: string;
  department?: string;
  doctor?: string;
  timestamp?: string;
}

export interface Violation {
  rule_id: string;
  rule_type: string;
  message: string;
  suggestion: string;
  severity: string;
  estimated_reject_amount?: number;
}

export interface AuditResult {
  order_id: string;
  violations: Violation[];
  timestamp: string;
}

export interface Rule {
  rule_id: string;
  type: string;
  condition: Record<string, unknown>;
  violation_msg: string;
  suggestion: string;
  severity?: string;
}

export interface RuleSet {
  rules: Rule[];
  metadata?: {
    name: string;
    version: string;
    description?: string;
  };
}
