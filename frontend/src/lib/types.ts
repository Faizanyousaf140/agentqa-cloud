// Response shapes of the Django API (/api/v1). Keep in sync with the backend serializers.

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface User {
  id: number;
  email: string;
  name: string;
  date_joined: string;
}

export interface Project {
  id: number;
  name: string;
  description: string;
  base_url: string;
  document_count: number;
  test_case_count: number;
  created_at: string;
  updated_at: string;
}

export type DocumentStatus = "pending" | "processing" | "processed" | "failed";
export type FileType = "pdf" | "txt" | "md";
export type IndexStatus = "pending" | "indexing" | "indexed" | "failed" | "skipped";

export interface ProjectDocument {
  id: number;
  project: number;
  original_filename: string;
  file_type: FileType;
  size_bytes: number;
  status: DocumentStatus;
  error_message: string;
  index_status: IndexStatus;
  index_error: string;
  chunk_count: number;
  text_preview: string;
  created_at: string;
  processed_at: string | null;
}

export interface ProjectDocumentDetail extends ProjectDocument {
  extracted_text: string;
}

export type TestType = "positive" | "negative" | "boundary" | "edge";
export type Priority = "low" | "medium" | "high" | "critical";
export type Severity = "trivial" | "minor" | "major" | "critical";
export type ReviewStatus = "draft" | "approved" | "rejected";

export interface TestCase {
  id: number;
  project: number;
  number: number;
  code: string;
  title: string;
  description: string;
  requirement_ref: string;
  requirement_id: number | null;
  evidence_quote: string;
  preconditions: string;
  steps: string[];
  expected_result: string;
  execution_check: string;
  test_type: TestType;
  priority: Priority;
  severity: Severity;
  status: ReviewStatus;
  source: "manual" | "ai" | "rules";
  reviewed_by: number | null;
  reviewed_at: string | null;
  review_note: string;
  created_at: string;
  updated_at: string;
}

export type TestCaseInput = Pick<
  TestCase,
  | "title"
  | "description"
  | "requirement_ref"
  | "preconditions"
  | "steps"
  | "expected_result"
  | "execution_check"
  | "test_type"
  | "priority"
  | "severity"
>;

type Counts<K extends string> = Record<K, number>;

export interface Dashboard {
  totals: { projects: number; test_cases: number; documents: number };
  test_cases_by_status: Counts<ReviewStatus>;
  test_cases_by_type: Counts<TestType>;
  documents_by_status: Counts<DocumentStatus>;
  executions_by_status: Counts<ExecutionStatus>;
  recent_failures: Array<Pick<Execution, "id" | "case_code" | "case_title" | "status" | "finished_at"> & { project_id: number }>;
  recent_projects: Array<{
    id: number;
    name: string;
    document_count: number;
    test_case_count: number;
    approved_count: number;
    updated_at: string;
  }>;
}

export interface ProjectSummary {
  project: { id: number; name: string };
  documents: { total: number; by_status: Counts<DocumentStatus> };
  executions: Counts<ExecutionStatus>;
  requirement_coverage: { total: number; linked: number };
  test_cases: {
    total: number;
    by_status: Counts<ReviewStatus>;
    by_type: Counts<TestType>;
    by_priority: Counts<Priority>;
  };
}

export interface AuthResponse {
  user: User;
}

export interface SearchHit {
  document_id: number;
  document_name: string;
  chunk_id: number;
  chunk_index: number;
  char_start: number;
  char_end: number;
  excerpt: string;
  score: number;
}

export interface SearchResponse {
  query: string;
  embedding_model: string;
  results: SearchHit[];
}

export type RequirementKind = "functional" | "non_functional";
export type GenerationProvider = "rules" | "openai" | "anthropic";

export interface Requirement {
  id: number;
  code: string;
  document: number;
  document_name: string;
  title: string;
  kind: RequirementKind;
  source_quote: string;
  char_start: number;
  char_end: number;
  acceptance_criteria: string[];
  ambiguities: string[];
  provider: GenerationProvider;
  test_case_count: number;
  created_at: string;
}

export interface WorkflowRun {
  id: string;
  kind: "analysis" | "generation";
  status: "queued" | "running" | "succeeded" | "failed";
  document: number;
  document_name: string;
  requirement: number | null;
  requirement_code: string | null;
  provider: GenerationProvider;
  model: string;
  output_count: number;
  discarded_count: number;
  error_message: string;
  created_at: string;
  finished_at: string | null;
}

export type ExecutionStatus = "queued" | "running" | "passed" | "failed" | "skipped" | "error";

export interface ExecutionCheck {
  id: string;
  label: string;
  framework: "pytest" | "playwright";
}

export interface Execution {
  id: string;
  test_case: number | null;
  case_code: string;
  case_title: string;
  check_id: string;
  check_label: string;
  framework: ExecutionCheck["framework"];
  status: ExecutionStatus;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
}

export interface ExecutionDetail extends Execution {
  logs: string;
  screenshot: string;
  failure_analysis: Partial<{
    provider: GenerationProvider;
    category: "application_bug" | "test_issue" | "environment" | "inconclusive";
    evidence: string;
    hypothesis: string;
    next_step: string;
  }>;
}
