import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

interface PhasePlaceholderProps {
  title: string;
  description: string;
}

/** Navigation shell page for features that belong to later phases. */
export function PhasePlaceholder({ title, description }: PhasePlaceholderProps) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          {title}
        </h1>
        <p className="mt-1 text-sm text-slate-500">{description}</p>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between gap-4">
            <CardTitle>Planned for a future phase</CardTitle>
            <Badge variant="neutral">Not implemented in Phase 1</Badge>
          </div>
          <CardDescription>
            This page is a navigation shell. Its features are outside the
            Phase 1 foundation scope.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-slate-600">
            Phase 1 delivers the application shell, health checks, database
            migrations, and local infrastructure. Business features arrive in
            later phases.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
