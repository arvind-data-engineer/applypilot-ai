import { ResumeReviewPage } from "@/components/resumes/resume-review-page";

export default async function ResumeReviewRoute({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const resumeId = Number.parseInt(id, 10);
  return <ResumeReviewPage resumeId={Number.isNaN(resumeId) ? 0 : resumeId} />;
}
