"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type ChangeEvent } from "react";

import { ProfileNav } from "@/components/profile/profile-nav";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ErrorMessage, SuccessMessage } from "@/components/ui/field";
import {
  activateResume,
  deleteResume,
  listResumes,
  uploadResume,
} from "@/lib/api-client";
import { RESUME_ACCEPTED_EXTENSIONS, RESUME_MAX_UPLOAD_BYTES } from "@/lib/app-config";
import {
  EXTRACTION_STATUS_LABELS,
  extractionStatusVariant,
  formatDateTime,
  formatFileSize,
} from "@/lib/profile-labels";
import type { Resume } from "@/types/api";

function validateFile(file: File): string | null {
  const name = file.name.toLowerCase();
  const hasValidExtension = RESUME_ACCEPTED_EXTENSIONS.some((extension) =>
    name.endsWith(extension),
  );
  if (!hasValidExtension) {
    return "Only PDF and DOCX files are supported.";
  }
  if (file.size === 0) {
    return "The selected file is empty.";
  }
  if (file.size > RESUME_MAX_UPLOAD_BYTES) {
    return "The resume exceeds the 10 MB maximum size.";
  }
  return null;
}

export function ResumeManagerPage() {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const data = await listResumes();
        if (!active) return;
        setResumes(data);
      } catch (loadError) {
        if (!active) return;
        setError(loadError instanceof Error ? loadError.message : "Unable to load resumes.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    setError(null);
    setSuccess(null);
    const file = event.target.files?.[0] ?? null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      return;
    }
    setSelectedFile(file);
  }

  async function handleUpload() {
    setError(null);
    setSuccess(null);
    if (!selectedFile) {
      setError("Choose a PDF or DOCX resume file first.");
      return;
    }
    const validationError = validateFile(selectedFile);
    if (validationError) {
      setError(validationError);
      return;
    }
    setUploading(true);
    try {
      const created = await uploadResume(selectedFile);
      setResumes((previous) => [created, ...previous]);
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      setSuccess(
        `Uploaded ${created.original_filename} as version ${created.version_number}. Extraction status: ${
          EXTRACTION_STATUS_LABELS[created.extraction_status] ?? created.extraction_status
        }.`,
      );
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : "Unable to upload resume.");
    } finally {
      setUploading(false);
    }
  }

  async function handleActivate(id: number) {
    setError(null);
    setSuccess(null);
    setBusyId(id);
    try {
      const activated = await activateResume(id);
      setResumes((previous) =>
        previous.map((item) =>
          item.id === activated.id
            ? activated
            : { ...item, is_active: false },
        ),
      );
      setSuccess(`${activated.original_filename} is now the active resume.`);
    } catch (activateError) {
      setError(
        activateError instanceof Error ? activateError.message : "Unable to set active resume.",
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleDelete(id: number) {
    setError(null);
    setSuccess(null);
    setBusyId(id);
    try {
      await deleteResume(id);
      setConfirmDeleteId(null);
      const remaining = resumes.filter((item) => item.id !== id);
      setResumes(remaining);
      setSuccess("Resume deleted.");
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : "Unable to delete resume.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Resume Manager
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload resumes, manage versions and review extracted information before it reaches
          your profile.
        </p>
      </div>

      <ProfileNav />

      {error ? <ErrorMessage>{error}</ErrorMessage> : null}
      {success ? <SuccessMessage>{success}</SuccessMessage> : null}

      <Card>
        <CardHeader>
          <CardTitle>Upload a resume</CardTitle>
          <CardDescription>
            Supported formats: PDF and DOCX. Maximum size: 10 MB. Files are stored privately
            on this computer.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <input
              ref={fileInputRef}
              id="resume-file"
              aria-label="Choose resume file"
              type="file"
              accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
              onChange={handleFileChange}
              className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-slate-100 file:px-3 file:py-2 file:text-sm file:font-medium file:text-slate-700 hover:file:bg-slate-200"
            />
            <Button onClick={handleUpload} disabled={uploading || !selectedFile}>
              {uploading ? "Uploading..." : "Upload resume"}
            </Button>
          </div>
          {selectedFile ? (
            <p className="text-xs text-slate-500" data-testid="selected-file">
              Selected: {selectedFile.name} ({formatFileSize(selectedFile.size)})
            </p>
          ) : null}
          <p className="text-xs text-slate-400">
            Extraction runs after upload. Suggestions stay unverified until you confirm them.
          </p>
        </CardContent>
      </Card>

      {loading ? (
        <Card>
          <CardContent>
            <p data-testid="resumes-loading" className="text-sm text-slate-500">
              Loading resumes...
            </p>
          </CardContent>
        </Card>
      ) : resumes.length === 0 ? (
        <Card>
          <CardContent>
            <p data-testid="resumes-empty" className="text-sm text-slate-500">
              No resumes uploaded yet. Upload a PDF or DOCX file to get started.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-3">
          {resumes.map((resume) => (
            <Card key={resume.id} data-testid={`resume-item-${resume.id}`}>
              <CardContent className="space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-base font-semibold text-slate-900">
                        {resume.original_filename}
                      </h3>
                      <Badge variant="neutral">Version {resume.version_number}</Badge>
                      {resume.is_active ? <Badge variant="success">Active</Badge> : null}
                      <Badge variant={extractionStatusVariant(resume.extraction_status)}>
                        {EXTRACTION_STATUS_LABELS[resume.extraction_status] ??
                          resume.extraction_status}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-500">
                      {resume.file_type.toUpperCase()} · {formatFileSize(resume.file_size_bytes)} ·
                      Uploaded {formatDateTime(resume.uploaded_at)}
                    </p>
                    {resume.extraction_error ? (
                      <p className="text-xs text-red-600">{resume.extraction_error}</p>
                    ) : null}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Link
                      href={`/resume-manager/${resume.id}`}
                      className="inline-flex h-8 items-center rounded-md border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 hover:bg-slate-100"
                    >
                      Review
                    </Link>
                    {!resume.is_active ? (
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={busyId === resume.id}
                        onClick={() => handleActivate(resume.id)}
                      >
                        Set active
                      </Button>
                    ) : null}
                    {confirmDeleteId === resume.id ? (
                      <>
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-red-200 text-red-700 hover:bg-red-50"
                          disabled={busyId === resume.id}
                          onClick={() => handleDelete(resume.id)}
                        >
                          {busyId === resume.id ? "Deleting..." : "Confirm delete"}
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setConfirmDeleteId(null)}
                        >
                          Cancel
                        </Button>
                      </>
                    ) : (
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-red-200 text-red-700 hover:bg-red-50"
                        onClick={() => setConfirmDeleteId(resume.id)}
                      >
                        Delete
                      </Button>
                    )}
                  </div>
                </div>
                <p className="font-mono text-xs text-slate-400">
                  SHA-256: {resume.sha256.slice(0, 16)}…
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
