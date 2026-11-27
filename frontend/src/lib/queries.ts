"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { api, toQuery } from "./api";
import type {
  Dashboard,
  DocumentStatus,
  Execution,
  ExecutionCheck,
  ExecutionDetail,
  ExecutionStatus,
  Paginated,
  Project,
  ProjectDocument,
  ProjectDocumentDetail,
  ProjectSummary,
  SearchResponse,
  Priority,
  Requirement,
  RequirementKind,
  ReviewStatus,
  TestCase,
  TestCaseInput,
  TestType,
  WorkflowRun,
} from "./types";

// Every project-scoped query key starts with ["projects", ...] so one invalidation refreshes it all.
function refreshProjectData(qc: QueryClient) {
  void qc.invalidateQueries({ queryKey: ["projects"] });
  void qc.invalidateQueries({ queryKey: ["dashboard"] });
}

// ---- dashboard / projects -----------------------------------------------------------

export const useDashboard = () => useQuery({ queryKey: ["dashboard"], queryFn: () => api<Dashboard>("/dashboard/") });

export function useProjects(params: { search?: string; page?: number }) {
  return useQuery({
    queryKey: ["projects", "list", params],
    queryFn: () => api<Paginated<Project>>(`/projects/${toQuery(params)}`),
    placeholderData: keepPreviousData,
  });
}

export const useProject = (id: number) =>
  useQuery({ queryKey: ["projects", "detail", id], queryFn: () => api<Project>(`/projects/${id}/`) });

export const useProjectSummary = (id: number) =>
  useQuery({ queryKey: ["projects", id, "summary"], queryFn: () => api<ProjectSummary>(`/projects/${id}/summary/`) });

export type ProjectInput = Pick<Project, "name" | "description" | "base_url">;

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: ProjectInput) => api<Project>("/projects/", { method: "POST", json: input }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useUpdateProject(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: Partial<ProjectInput>) => api<Project>(`/projects/${id}/`, { method: "PATCH", json: input }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/projects/${id}/`, { method: "DELETE" }),
    onSuccess: () => refreshProjectData(qc),
  });
}

// ---- documents ----------------------------------------------------------------------

/** True while a background worker is still extracting text or building the search index. */
export const isBusy = (d: ProjectDocument) =>
  d.status === "pending" ||
  d.status === "processing" ||
  (d.status === "processed" && (d.index_status === "pending" || d.index_status === "indexing"));

export function useDocuments(projectId: number, params: { status?: DocumentStatus | ""; page?: number }) {
  return useQuery({
    queryKey: ["projects", projectId, "documents", "list", params],
    queryFn: () => api<Paginated<ProjectDocument>>(`/projects/${projectId}/documents/${toQuery(params)}`),
    placeholderData: keepPreviousData,
    // Uploads are processed in the background: keep checking until nothing is in progress.
    refetchInterval: (query) => (query.state.data?.results.some(isBusy) ? 1500 : false),
  });
}

export const useDocumentText = (projectId: number, documentId: number | null) =>
  useQuery({
    queryKey: ["projects", projectId, "documents", "detail", documentId],
    queryFn: () => api<ProjectDocumentDetail>(`/projects/${projectId}/documents/${documentId}/`),
    enabled: documentId !== null,
  });

export function useUploadDocument(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api<ProjectDocument>(`/projects/${projectId}/documents/`, { method: "POST", form });
    },
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useDeleteDocument(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/projects/${projectId}/documents/${id}/`, { method: "DELETE" }),
    onSuccess: () => refreshProjectData(qc),
  });
}

// ---- test cases ---------------------------------------------------------------------

export interface TestCaseFilters {
  search?: string;
  status?: ReviewStatus | "";
  test_type?: TestType | "";
  priority?: Priority | "";
  requirement_id?: number;
  page?: number;
}

export function useTestCases(projectId: number, filters: TestCaseFilters) {
  return useQuery({
    queryKey: ["projects", projectId, "testcases", "list", filters],
    queryFn: () => api<Paginated<TestCase>>(`/projects/${projectId}/testcases/${toQuery({ ...filters })}`),
    placeholderData: keepPreviousData,
  });
}

export const useTestCase = (projectId: number, id: number | null) =>
  useQuery({
    queryKey: ["projects", projectId, "testcases", "detail", id],
    queryFn: () => api<TestCase>(`/projects/${projectId}/testcases/${id}/`),
    enabled: id !== null,
  });

export function useCreateTestCase(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: TestCaseInput) => api<TestCase>(`/projects/${projectId}/testcases/`, { method: "POST", json: input }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useUpdateTestCase(projectId: number, id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: TestCaseInput) => api<TestCase>(`/projects/${projectId}/testcases/${id}/`, { method: "PATCH", json: input }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useDeleteTestCase(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<void>(`/projects/${projectId}/testcases/${id}/`, { method: "DELETE" }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useReviewTestCase(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (v: { id: number; decision: "approve" | "reject"; note: string }) =>
      api<TestCase>(`/projects/${projectId}/testcases/${v.id}/${v.decision}/`, { method: "POST", json: { note: v.note } }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useReindexDocument(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<ProjectDocument>(`/projects/${projectId}/documents/${id}/reindex/`, { method: "POST" }),
    onSuccess: () => refreshProjectData(qc),
  });
}

// ---- search -------------------------------------------------------------------------

export function useSearch(projectId: number) {
  return useMutation({
    mutationFn: (query: string) =>
      api<SearchResponse>(`/projects/${projectId}/search/`, { method: "POST", json: { query } }),
  });
}

export const isActiveRun = (run: WorkflowRun) => run.status === "queued" || run.status === "running";

export function useRequirements(projectId: number, filters: { kind?: RequirementKind | ""; search?: string; page: number }) {
  return useQuery({
    queryKey: ["projects", projectId, "requirements", "list", filters],
    queryFn: () => api<Paginated<Requirement>>(`/projects/${projectId}/requirements/${toQuery(filters)}`),
    placeholderData: keepPreviousData,
  });
}

export const useRequirement = (projectId: number, id: number) =>
  useQuery({
    queryKey: ["projects", projectId, "requirements", "detail", id],
    queryFn: () => api<Requirement>(`/projects/${projectId}/requirements/${id}/`),
  });

export function useWorkflowRuns(projectId: number) {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: ["projects", projectId, "workflow-runs"],
    queryFn: () => api<Paginated<WorkflowRun>>(`/projects/${projectId}/workflow-runs/`),
    refetchInterval: (query) => (query.state.data?.results.some(isActiveRun) ? 1500 : false),
  });
  const completedRuns = query.data?.results.filter((run) => run.status === "succeeded").map((run) => run.id).join(",");
  useEffect(() => {
    if (completedRuns) refreshProjectData(qc);
  }, [completedRuns, qc]);
  return query;
}

export function useAnalyzeDocument(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (documentId: number) =>
      api<WorkflowRun>(`/projects/${projectId}/requirements/analyze/`, { method: "POST", json: { document_id: documentId } }),
    onSuccess: () => refreshProjectData(qc),
  });
}

export function useGenerateTestCases(projectId: number, requirementId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<WorkflowRun>(`/projects/${projectId}/requirements/${requirementId}/generate/`, { method: "POST" }),
    onSuccess: () => refreshProjectData(qc),
  });
}

const isExecuting = (run: Execution) => run.status === "queued" || run.status === "running";

export const useExecutionChecks = () => useQuery({
  queryKey: ["execution-checks"],
  queryFn: () => api<ExecutionCheck[]>("/execution-checks/"),
  staleTime: 300_000,
});

export function useExecutions(projectId: number, filters: { status: ExecutionStatus | ""; page: number }) {
  return useQuery({
    queryKey: ["projects", projectId, "executions", "list", filters],
    queryFn: () => api<Paginated<Execution>>(`/projects/${projectId}/executions/${toQuery(filters)}`),
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) => state.data?.results.some(isExecuting) ? 1500 : false,
  });
}

export function useExecution(projectId: number, id: string) {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: ["projects", projectId, "executions", "detail", id],
    queryFn: () => api<ExecutionDetail>(`/projects/${projectId}/executions/${id}/`),
    refetchInterval: ({ state }) => state.data && isExecuting(state.data) ? 1500 : false,
  });
  const completed = Boolean(query.data?.finished_at);
  useEffect(() => {
    if (completed) refreshProjectData(qc);
  }, [completed, qc]);
  return query;
}

export function useStartExecution(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (testCaseId: number) => api<Execution>(`/projects/${projectId}/executions/`, {
      method: "POST", json: { test_case_id: testCaseId },
    }),
    onSuccess: () => refreshProjectData(qc),
  });
}
