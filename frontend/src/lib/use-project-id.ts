"use client";

import { useParams } from "next/navigation";

/** Project id from the /projects/[projectId] URL segment. */
export function useProjectId(): number {
  const params = useParams<{ projectId: string }>();
  return Number(params.projectId);
}
