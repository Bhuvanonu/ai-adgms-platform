export interface User {
  id: number;
  email: string;
  username: string;
  full_name: string;
  role: "admin" | "faculty" | "hod";
  department?: string;
  employee_id?: string;
  phone?: string;
  is_active: boolean;
  last_login_at?: string | null;
  created_at?: string | null;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  database: string;
}

export interface CourseOutcome {
  code: string;
  description: string;
  blooms_level: string;
}

export interface SyllabusModule {
  module_number: number;
  module_name: string;
  hours?: number;
  raw_content?: string;
  topics?: Array<{ title: string; hours?: number } | string>;
}

export interface LessonPlanEntry {
  sl_no: number;
  week_no: string;
  planned_date: string;
  module_no: number | string;
  topic: string;
  methodology: string;
  execution_date: string;
  co: string;
  rbt_level: string;
  sign?: string;
}

export interface StudentEntry {
  usn: string;
  name: string;
}

export interface SectionStatus {
  section_no: number;
  slug: string;
  title: string;
  short_title: string;
  source_type: string;
  attachment_key?: string;
  description: string;
  readiness: "ready" | "needs_data" | "manual_optional";
}

export interface CourseFile {
  id: number;
  title: string;
  faculty_name: string;
  academic_year: string;
  batch: string;
  term_type: string;
  semester: string;
  section: string;
  subject_code: string;
  sub_code: string;
  subject_name: string;
  short_name: string;
  course_type: string;
  department: string;
  ltp: string;
  credits: number;
  total_hours: number;
  cie_marks_max: number;
  see_marks_max: number;
  exam_hours: number;
  sem_start_date?: string;
  sem_end_date?: string;
  test1_schedule?: string;
  test2_schedule?: string;
  calendar_id?: number | null;
  status: "DRAFT" | "SUBMITTED" | "UNDER_REVIEW" | "CHANGES_REQUESTED" | "APPROVED" | "REJECTED";
  validation_status: string;
  current_version: number;
  is_locked: boolean;
  sections_data: Record<string, any>;
  sections_status?: SectionStatus[];
  ready_sections_count?: number;
  total_sections_count?: number;
  students_count?: number;
  computed_cie?: {
    all: any[];
    bright: any[];
    weak: any[];
  };
  updated_at?: string;
  created_at?: string;
}

export interface ValidationReport {
  status: "valid" | "warnings" | "invalid";
  can_submit: boolean;
  critical_errors: Array<{ section: string; message: string }>;
  warnings: Array<{ section: string; message: string }>;
  suggestions: Array<{ section: string; message: string }>;
  summary: { critical_count: number; warning_count: number; suggestion_count: number };
}

export interface DashboardStats {
  total_course_files: number;
  status_breakdown: Record<string, number>;
  draft: number;
  submitted: number;
  under_review: number;
  changes_requested: number;
  approved: number;
  rejected: number;
  total_users?: number | null;
  total_templates: number;
  total_uploads: number;
  total_calendars: number;
}
