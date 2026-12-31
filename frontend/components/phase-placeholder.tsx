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
            <Badge variant="neutral">Planned</Badge>
          </div>
          <CardDescription>
            This page is a navigation shell for a feature that has not been
            implemented yet.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-slate-600">
            This feature is planned for a later project phase. The available
            profile, resume, job discovery, and job matching features are
            ready to use from the navigation.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
