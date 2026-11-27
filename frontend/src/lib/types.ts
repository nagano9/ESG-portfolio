export type Role = "admin" | "portfolio_manager" | "esg_analyst" | "viewer";
export const ROLE_LABEL: Record<Role, string> = {
  admin: "Admin",
  portfolio_manager: "Portfolio Manager",
  esg_analyst: "ESG Analyst",
  viewer: "Viewer",
};
export const TECHNOLOGIES = ["Solar PV", "Floating Solar", "Hydro", "Mini Hydro", "Wind", "Geothermal", "Biomass"] as const;
export const STATUSES = ["Operation", "Construction", "Development", "Archived"] as const;
export const STATUS_LABEL: Record<string, string> = { Operation: "Operasi", Construction: "Konstruksi", Development: "Pengembangan", Archived: "Diarsipkan" };
export const TECH_LABEL: Record<string, string> = {
  "Solar PV": "PLTS", "Floating Solar": "PLTS Terapung", Hydro: "PLTA", "Mini Hydro": "PLTM", Wind: "PLTB", Geothermal: "PLTP", Biomass: "PLTBm",
};

export interface User { id: number; email: string; full_name: string; role: Role; is_active: boolean; can_view_investor?: boolean }
export interface JVC { id: number; name: string; partner: string; established_year: number | null; description: string; project_count: number; total_capacity_mw: number }
export interface Project {
  id: number; name: string; jvc_id: number; jvc_name: string; province: string; regency: string;
  latitude: number | null; longitude: number | null; technology: string; capacity_mw: number; status: string;
  cod_date: string | null; cod_baseline_date: string | null; ppa_tariff_usd_cent_kwh: number | null; ppa_tariff_idr_kwh: number | null; source_ref: string; equity_share_pct: number; grid_system: string;
  es_category: string | null; net_capacity_mw: number;
}
export interface Financial {
  capex_usd_million: number | null; opex_usd_million_per_year: number | null; project_irr_pct: number | null;
  equity_irr_pct: number | null; lcoe_usd_cent_kwh: number | null; irr_basis: "aktual" | "estimasi"; as_of: string | null; notes: string; source_ref: string;
}
export interface ProductionRecord { id: number; project_id: number; project_name: string; period_year: number; period_month: number; gwh: number; capacity_factor: number | null; availability_pct: number | null; source_ref: string }
export interface EmissionFactor { id: number; grid_system: string; year: number; factor_tco2_per_mwh: number; source: string; is_verified: boolean }
export interface ScopeAssumption { id: number; technology: string; scope1_tco2e_per_gwh: number; aux_import_pct: number; scope3_tco2e_per_gwh: number; note: string }
export interface EmissionRow {
  project_id: number; project_name: string; technology: string; grid_system: string; year: number; gwh: number;
  equity_share_pct: number; factor: number; factor_grid: string; factor_year: number | null; factor_verified: boolean;
  avoided_tco2e: number; scope1_tco2e: number; scope2_tco2e: number; scope3_tco2e: number; net_avoided_tco2e: number; avoided_equity_tco2e: number;
}
export interface EmissionTotals {
  gwh: number; avoided_tco2e: number; avoided_equity_tco2e: number; scope1_tco2e: number; scope2_tco2e: number; scope3_tco2e: number;
  net_avoided_tco2e: number; intensity_tco2e_per_gwh: number | null; avoided_per_gwh: number | null; unverified_factors: boolean;
}
export interface EmissionSummary {
  years: number[]; selected_year: number | null; locked: boolean; totals: EmissionTotals; cumulative_avoided_tco2e: number; cumulative_all_years_tco2e: number;
  avoided_per_mw: number | null; by_project: EmissionRow[]; by_year: (EmissionTotals & { year: number; cumulative_avoided_tco2e: number })[];
}
export interface DashProject {
  id: number; name: string; jvc_name: string; technology: string; status: string; province: string; regency: string;
  latitude: number | null; longitude: number | null; capacity_mw: number; equity_share_pct: number; gwh: number | null;
  avoided_tco2e: number | null; risk_level: string | null;
}
export interface Dashboard {
  years: number[]; selected_year: number | null;
  kpis: Record<string, number> & { unverified_factors: boolean; yoy_like_for_like_pct: number | null };
  by_technology: { label: string; capacity_mw: number; count: number }[];
  by_status: { label: string; capacity_mw: number; count: number }[];
  annual: { year: number; gwh: number; avoided_tco2e: number }[];
  projects: DashProject[];
}
export interface RiskOverview {
  project_id: number; project_name: string; technology: string; status: string; es_category: string | null;
  risk_level: string | null; risk_score: number | null; assessed_on: string | null; hazards: Record<string, number> | null;
  checklist_full: number; checklist_partial: number; checklist_applicable: number;
}
export interface Checklist { project_id: number; project_name: string; es_category: string | null; items: { code: string; title: string; description: string; status: string; evidence: string }[] }
export interface AuditEntry { id: number; timestamp: string; user_email: string; action: string; entity: string; entity_id: string; summary: string; changes: Record<string, { dari: unknown; ke: unknown }> | null }

type Flag = "ok" | "watch" | "act" | null;
export interface PerfRow {
  project_id: number; project_name: string; technology: string; status: string; months_reported: number; prorata_method: string | null; monthly_gwh: number[] | null; actual_gwh: number | null;
  annualized_gwh: number | null; target_basis: string | null; target_gwh: number | null; prorata_target_gwh: number | null;
  target_gwh_rkap: number | null; p50_gwh: number | null; p90_gwh: number | null; target_availability_pct: number | null;
  achievement: number | null; gap_gwh: number | null; status_flag: Flag; below_p90: boolean;
}
export interface Performance {
  years: number[]; selected_year: number | null; locked: boolean; rows: PerfRow[];
  summary: { actual_gwh: number; prorata_target_gwh: number; achievement: number | null; projects_with_target: number; projects_behind: number; projects_below_p90: number };
  schedule: { project_id: number; project_name: string; status: string; cod_baseline_date: string; cod_date: string; slip_days: number }[];
}
export interface InvestorRow {
  jvc_id: number; jvc_name: string; partner: string; capacity_mw: number; has_data: boolean; equity_paid_usd_million: number | null;
  equity_unpaid_commitment_usd_million: number | null; dividends_received_usd_million: number | null; total_debt_usd_million: number | null;
  dscr_actual: number | null; dscr_covenant_min: number | null; covenant_notes: string | null; dscr_headroom: number | null; dscr_flag: Flag;
  cumulative_dividends_usd_million: number; cash_yield_pct: number | null; dpi: number | null;
}
export interface Investor { years: number[]; selected_year: number | null; locked: boolean; rows: InvestorRow[]; summary: Record<string, number | null> & { coverage: string } }
export type MetricRow = { project_id: number; project_name: string; year: number; ltifr: number | null } & Record<string, number | null | string>;
export interface EsgMetrics {
  years: number[]; selected_year: number | null; locked: boolean; rows: MetricRow[];
  summary: Record<string, number | null> & { coverage: string }; gri_map: { metric: string; reference: string; definition: string }[];
}
export interface Period { year: number; locked: boolean; locked_at: string | null; locked_by: string | null; note: string; avoided_tco2e: number; gwh: number; unverified_factors: boolean }
export interface ApprovalItem {
  id: number; action: string; action_label: string; summary: string; changes: Record<string, { dari: unknown; ke: unknown }> | null;
  status: "pending" | "approved" | "rejected" | "cancelled"; requested_by: string; requested_at: string; reviewed_by: string | null;
  reviewed_at: string | null; review_note: string; can_review: boolean; can_cancel: boolean; reviewer_roles: Role[];
}
export interface Approvals { approval_required: boolean; items: ApprovalItem[]; pending_total: number; pending_for_me: number }
export interface Alert { severity: "act" | "watch"; category: string; title: string; detail: string; href: string }
