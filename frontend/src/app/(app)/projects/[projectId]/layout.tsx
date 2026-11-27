import { ProjectShell } from "@/features/projects/project-shell";

export default function ProjectLayout({ children }: LayoutProps<"/projects/[projectId]">) {
  return <ProjectShell>{children}</ProjectShell>;
}
