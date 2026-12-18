export type RiskCategory = 'Critical Risk' | 'High Risk' | 'Low Risk';
export type StakeholderType = 'instructor' | 'hod' | 'parent';
export type ReportStatus = 'DRAFT' | 'APPROVED' | 'SENT' | 'FAILED' | 'REJECTED';

export interface Student {
  id: number;
  student_id: string;
  full_name: string;
  student_email: string;
  parent_name: string;
  parent_email: string;
  phone_number: string | null;
  department: string;
  program_class: string;
  semester: string;
  course: string;
  instructor_name: string;
  instructor_email: string;
  hod_name: string;
  hod_email: string;
  total_classes_held: number;
  classes_attended: number;
  attendance_percentage: number;
  total_marks: number;
  obtained_marks: number;
  marks_percentage: number;
  risk_category: RiskCategory;
  risk_score: number;
  risk_explanation: string;
  violated_criteria: string[];
  last_assessment_date: string;
  created_at: string;
  updated_at: string;
}

export interface FeatureContribution {
  feature: string;
  actual_value: number;
  threshold_value: number;
  deficit: number;
  margin: number;
  violated: boolean;
  violation_points: number;
  deficit_points: number;
  total_points: number;
  share_percentage: number;
  description: string;
}

export interface RuleEvaluation {
  rule_id: string;
  condition: string;
  triggered: boolean;
  detail: string;
}

export interface XAIExplanation {
  student_id: string;
  full_name: string;
  method: string;
  formula_description: string;
  risk_category: RiskCategory;
  supplementary_risk_score: number;
  proximity_warning: boolean;
  proximity_note: string | null;
  actual_attendance: number;
  required_attendance: number;
  attendance_deficit: number;
  attendance_margin: number;
  actual_marks: number;
  required_marks: number;
  marks_deficit: number;
  marks_margin: number;
  violated_criteria: string[];
  human_reasons: string[];
  summary_explanation: string;
  rule_trace: RuleEvaluation[];
  feature_contributions: FeatureContribution[];
  suggested_interventions: string[];
  urgency_level: string;
}

export interface StakeholderReport {
  id: number;
  student_pk: number;
  student_id: string | null;
  student_name: string | null;
  risk_category: RiskCategory | null;
  stakeholder_type: StakeholderType;
  recipient_name: string;
  recipient_email: string;
  subject: string;
  body: string;
  provider_used: string;
  model_used: string;
  risk_category_at_generation: string;
  fact_snapshot: Record<string, unknown>;
  status: ReportStatus;
  approved_by: string | null;
  approved_at: string | null;
  sent_at: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface StudentDetail extends Student {
  xai: XAIExplanation;
  reports: StakeholderReport[];
}

export interface PaginatedStudents {
  items: Student[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface DashboardAnalytics {
  kpis: {
    total_students: number;
    low_risk_students: number;
    high_risk_students: number;
    critical_risk_students: number;
    attendance_below_75: number;
    marks_below_50: number;
    total_alerts_generated: number;
    emails_pending: number;
    emails_sent: number;
    avg_attendance: number;
    avg_marks: number;
  };
  risk_distribution: { name: string; value: number; color: string }[];
  attendance_distribution: { bucket: string; count: number; below_threshold: boolean }[];
  marks_distribution: { bucket: string; count: number; below_threshold: boolean }[];
  risk_by_class: {
    group: string;
    program_class: string;
    semester: string;
    'Critical Risk': number;
    'High Risk': number;
    'Low Risk': number;
    total: number;
  }[];
  scatterplot_data: {
    id: number;
    student_id: string;
    full_name: string;
    program_class: string;
    attendance: number;
    marks: number;
    risk_category: RiskCategory;
    risk_score: number;
  }[];
  risk_trend: {
    date: string;
    'Critical Risk': number;
    'High Risk': number;
    'Low Risk': number;
    Flagged: number;
    total: number;
  }[];
  classes: string[];
  departments: string[];
}

export interface ImportResult {
  total_rows: number;
  created_count: number;
  updated_count: number;
  failed_count: number;
  errors: { row_number: number; student_id: string | null; error: string }[];
}

export interface EmailDeliveryLog {
  id: number;
  report_id: number;
  student_id: string;
  stakeholder_type: StakeholderType;
  recipient_email: string;
  subject: string;
  delivery_mode: string;
  delivery_status: string;
  message_id: string;
  detail: string;
  sent_at: string;
}

export interface SystemSettings {
  llm_provider: 'template' | 'gemini' | 'openai' | 'ollama' | 'bedrock';
  gemini_model: string;
  gemini_api_key_set: boolean;
  openai_base_url: string;
  openai_model: string;
  openai_api_key_set: boolean;
  ollama_base_url: string;
  ollama_model: string;
  bedrock_region: string;
  bedrock_model: string;
  smtp_enabled: boolean;
  smtp_host: string;
  smtp_port: number;
  smtp_username: string;
  smtp_password_set: boolean;
  smtp_use_tls: boolean;
  smtp_from_email: string;
  smtp_from_name: string;
}

export interface StudentFilters {
  search: string;
  program_class: string;
  risk_category: string;
  attendance_filter: string;
  marks_filter: string;
  sort_by: string;
  sort_dir: 'asc' | 'desc';
  page: number;
  page_size: number;
}
