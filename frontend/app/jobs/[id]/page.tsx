import { JobDetailsPage } from "@/components/jobs/job-details-page";

export default async function JobDetailsRoute({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const jobId = Number.parseInt(id, 10);
  return <JobDetailsPage jobId={Number.isNaN(jobId) ? 0 : jobId} />;
}
