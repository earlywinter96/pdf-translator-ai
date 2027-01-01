// components/FileUploaderWithPayment.tsx
/**
 * File Uploader with Payment Integration
 * Currently available: Gujarati, Hindi, Marathi and English.
 */

"use client";

import { enterpriseRequest } from "@/lib/enterprise";
import { useState, useCallback } from "react";
import { Upload, FileText, ArrowLeftRight, Zap, AlertCircle } from "lucide-react";
import { PageIntro } from "@/components/PageIntro";
import { useDropzone } from "react-dropzone";
import { detectPdfLanguage, uploadPDFForTranslation, SUPPORTED_LANGUAGES, PRIMARY_LANGUAGES } from "@/lib/api";
import { reportSiteError } from "@/lib/analytics";

const MAX_FILE_SIZE_MB = 25;
const MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024;

interface Props {
  onJobCreated: (
    jobId: string,
    sourceLanguage: string,
    targetLanguage: string,
    payment?: PaymentQuote,
  ) => void;
  enterprise?: { balance: number; translator: boolean; refresh: () => void };
  sessionId?: string | null;
}

export interface PaymentQuote {
  free_pages: number;
  paid_pages: number;
  amount_inr: number;
  billable_characters: number;
  pricing_model: string;
  pricing_basis?: "detected" | "scan_estimate" | "per_page";
  package_id?: string;
  package_name?: string;
  package_limit_pages?: number;
  package_limit_characters?: number;
  full_pdf_amount_inr?: number;
  full_pdf_details?: string;
  available_packages?: Array<{
    id: string;
    name: string;
    page_limit: number;
    amount_inr: number;
    max_characters: number;
    estimated_characters: number;
  }>;
}

export default function FileUploaderWithPayment({ onJobCreated, sessionId, enterprise }: Props) {
  const [quote, setQuote] = useState<{ cost: number; pages: number; scans: number; id: string } | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [sourceLanguage, setSourceLanguage] = useState("gujarati");
  const [targetLanguage, setTargetLanguage] = useState("english");
  const [detectedLanguage, setDetectedLanguage] = useState<string | null>(null);
  const [detectingLanguage, setDetectingLanguage] = useState(false);
  const [translationMode, setTranslationMode] = useState("formal");
  const [privacyConsent, setPrivacyConsent] = useState(false);
  
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sameLanguage = sourceLanguage.trim().toLowerCase() === targetLanguage.trim().toLowerCase();
  
  // ============================================================================
  // FILE UPLOAD
  // ============================================================================

  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    const uploadedFile = acceptedFiles[0];
    
    if (!uploadedFile) return;
    
    if (uploadedFile.size > MAX_FILE_SIZE_BYTES) {
      setError(`File too large. Maximum size is ${MAX_FILE_SIZE_MB}MB`);
      return;
    }
    
    if (!uploadedFile.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF files are supported');
      return;
    }
    
    setQuote(null);
    setFile(uploadedFile);
    setDetectedLanguage(null);
    setError(null);
    console.log('📄 File selected:', uploadedFile.name);
    setDetectingLanguage(true);
    try {
      const detected = await detectPdfLanguage(uploadedFile);
      const detectedKey = Object.entries(SUPPORTED_LANGUAGES).find(([, value]) => value.code === detected.detected)?.[0] ?? null;
      if (detectedKey) {
        setDetectedLanguage(detectedKey);
        setSourceLanguage(detectedKey);
      }
    } catch (detectionError) {
      console.warn("PDF language detection unavailable:", detectionError);
    } finally {
      setDetectingLanguage(false);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    disabled: isUploading,
    onDrop,
    accept: { 'application/pdf': ['.pdf'] },
    maxFiles: 1,
    multiple: false,
  });

  // ============================================================================
  // TRANSLATION SUBMISSION
  // ============================================================================

  const handleTranslate = async () => {
    if (sameLanguage) {
      const message = "Source and target languages are the same. Please select two different languages to translate.";
      setError(message);
      if (typeof window !== "undefined") window.alert(message);
      return;
    }
    if (!file) {
      setError('Please select a PDF file');
      return;
    }
    if (!privacyConsent) {
      setError('Please read and accept the Privacy Policy before uploading a PDF.');
      return;
    }
    setIsUploading(true);
    setError(null);

    try {
      console.log('🚀 Starting translation process...');
      console.log('   Source:', sourceLanguage);
      console.log('   Target:', targetLanguage);
      console.log('   Mode:', translationMode);
      console.log('   Translator: Sarvam AI');
      
      if (enterprise) {
        const body = new FormData();
        const id = quote?.id ?? crypto.randomUUID();
        body.append("file", file);
        body.append("source", sourceLanguage);
        body.append("target", targetLanguage);
        body.append("mode", translationMode);
        body.append("consent", String(privacyConsent));
        body.append("accepted", String(quote?.cost ?? 0));
        body.append("request_id", id);
        const result = await enterpriseRequest<{ cost: number; pages: number; scans: number; job_id?: string }>("translate", body);
        if (!result.job_id) setQuote({ ...result, id });
        else {
          enterprise.refresh();
          onJobCreated(result.job_id, sourceLanguage, targetLanguage);
        }
        return;
      }
      // Upload PDF
      const result = await uploadPDFForTranslation({
        file,
        source_language: sourceLanguage,
        target_language: targetLanguage,
        mode: translationMode,
        session_id: sessionId ?? undefined,
        privacy_consent: privacyConsent,
      });

      if (result.status === "processing_preview") {
        // The backend has started only page 1. The payment control is shown
        // after this preview is ready, not immediately after upload.
        onJobCreated(result.job_id, sourceLanguage, targetLanguage, {
          free_pages: result.payment.free_pages,
          paid_pages: result.payment.paid_pages,
          amount_inr: result.payment.amount_inr,
          billable_characters: result.payment.billable_characters,
          pricing_model: result.payment.pricing_model,
          pricing_basis: result.payment.pricing_basis,
          package_id: result.payment.package_id,
          package_name: result.payment.package_name,
          package_limit_pages: result.payment.package_limit_pages,
          package_limit_characters: result.payment.package_limit_characters,
          full_pdf_amount_inr: result.payment.full_pdf_amount_inr,
          full_pdf_details: result.payment.full_pdf_details,
          available_packages: result.payment.available_packages,
        });
      } else {
        onJobCreated(result.job_id, sourceLanguage, targetLanguage);
      }
    } catch (err: unknown) {
      console.error('❌ Upload failed:', err);
      reportSiteError(err, "pdf_upload");
      setError(err instanceof Error ? err.message : 'Upload failed. Please try again.');
    } finally {
      setIsUploading(false);
    }
  };

  // ============================================================================
  // LANGUAGE SWITCHING
  // ============================================================================

  const swapLanguages = () => {
    setQuote(null);
    const temp = sourceLanguage;
    setSourceLanguage(targetLanguage);
    setTargetLanguage(temp);
  };

  // ============================================================================
  // RENDER
  // ============================================================================

  return (
    <div className="space-y-3 sm:space-y-4">
      <PageIntro title="Translate" accent="your PDF">
        {enterprise ? "Check the credit cost before translating." : "Preview the first page for free with Sarvam AI. No sign-up required."}
      </PageIntro>

      {/* File Upload */}
      <div
        {...getRootProps({role: "button", "aria-label": file ? "Replace PDF" : "Upload PDF"})}
        className={`
          relative rounded-2xl border-2 border-dashed px-4 py-3 sm:py-5 text-center cursor-pointer
          transition-all duration-300
          ${
            isDragActive
              ? "border-cyan-500 bg-cyan-500/10 scale-105"
              : file
              ? "border-green-500/50 bg-green-500/5"
              : "border-white/20 bg-white/5 hover:border-cyan-500/50 hover:bg-white/10"
          }
        `}
      >
        <input {...getInputProps()} />

        {file ? (
          <div className="space-y-1">
            <FileText className="w-8 h-8 mx-auto text-green-400" />
            <div>
              <p className="break-all text-white font-medium">{file.name}</p>
              <p className="text-sm text-gray-400">
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </p>
            </div>
            <p className="text-xs text-slate-400">
              Click or drag to replace
            </p>
          </div>
        ) : (
          <div className="space-y-1">
            <Upload className="w-8 h-8 mx-auto text-cyan-300" />
            <div>
              <p className="text-white font-medium">
                {isDragActive ? "Drop your PDF here" : "Upload PDF"}
              </p>
              <p className="text-sm text-gray-400 mt-1">
                Choose a file or drag it here
              </p>
            </div>
            <p className="text-xs text-slate-400">
              Digital or scanned PDF · Up to {MAX_FILE_SIZE_MB} MB
            </p>
          </div>
        )}
      </div>

      <section aria-label="Translation settings" className="space-y-4 rounded-2xl border border-white/10 bg-white/[0.04] p-4 sm:p-5">
        <div className="grid grid-cols-[1fr_auto_1fr] items-end gap-2 sm:gap-4">
          {(["From", "Swap", "To"] as const).map((label) => label === "Swap" ? (
            <button key={label} onClick={swapLanguages} aria-label="Swap languages" title="Swap languages"
              className="grid h-11 w-10 place-items-center rounded-lg text-cyan-300 hover:bg-white/10">
              <ArrowLeftRight size={19} />
            </button>
          ) : (
            <label key={label} className="min-w-0 text-sm text-slate-300">
              {label}
              <span className="relative mt-1.5 block">
              <select
                value={label === "From" ? sourceLanguage : targetLanguage}
                onChange={(e) => { setQuote(null); (label === "From" ? setSourceLanguage : setTargetLanguage)(e.target.value); }}
                className="h-11 w-full rounded-lg border border-white/15 bg-slate-900 px-2 text-base text-white focus:border-cyan-400 sm:px-3"
              >
                {PRIMARY_LANGUAGES.map(lang => (
                  <option key={lang} value={lang}>
                    {SUPPORTED_LANGUAGES[lang as keyof typeof SUPPORTED_LANGUAGES].name}
                  </option>
                ))}
              </select>
              <span aria-hidden="true" className="pointer-events-none absolute inset-y-1 left-1 right-5 flex items-center bg-slate-900 pl-1 capitalize text-white sm:hidden">
                {label === "From" ? sourceLanguage : targetLanguage}
              </span>
              </span>
            </label>
          ))}
        </div>
        {sameLanguage && !detectedLanguage && (
          <div className="rounded-lg border border-amber-400/30 bg-amber-400/10 p-3 text-sm text-amber-200">
            Select a different language in “To” to create a translation.
          </div>
        )}
        {detectedLanguage && sameLanguage && (
          <div className="rounded-lg border border-amber-400/40 bg-amber-400/10 p-3 text-sm text-amber-100" role="alert">
            This PDF appears to be {SUPPORTED_LANGUAGES[detectedLanguage as keyof typeof SUPPORTED_LANGUAGES]?.name ?? detectedLanguage}, the same as your target language. Please choose a different “To” language before translating.
          </div>
        )}
        {detectingLanguage && (
          <p className="text-xs text-cyan-200" role="status">Checking the PDF language…</p>
        )}

        <fieldset>
          <legend className="mb-2 text-sm text-slate-300">Translation style</legend>
          <div className="grid grid-cols-3 gap-2">
            {(["formal", "general", "casual"] as const).map(mode => (
              <button key={mode} onClick={() => { setQuote(null); setTranslationMode(mode); }} aria-pressed={translationMode === mode}
                className="min-h-11 rounded-lg border border-white/10 text-sm capitalize text-slate-300 hover:bg-white/5 aria-pressed:border-cyan-400 aria-pressed:bg-cyan-400/10 aria-pressed:text-cyan-200">
                {mode}
              </button>
            ))}
          </div>
          <p className="mt-2 text-sm text-slate-300" aria-live="polite">
            {translationMode === "formal" && "For legal documents, government forms and official letters."}
            {translationMode === "general" && "For textbooks, study guides and class notes."}
            {translationMode === "casual" && "For personal notes, informal writing and AI-generated books."}
          </p>
        </fieldset>
      </section>

      <label className="flex items-start gap-3 px-1 text-left text-sm text-gray-300">
        <input
          type="checkbox"
          checked={privacyConsent}
          onChange={(event) => setPrivacyConsent(event.target.checked)}
          className="mt-1 h-4 w-4 shrink-0 accent-cyan-500"
        />
        <span>
          I agree that LipiTranslate may temporarily process this PDF and extracted text to provide translation and OCR. I have read the{" "}
          <a href="/privacy" target="_blank" rel="noreferrer" className="text-cyan-300 underline underline-offset-2">Privacy Policy</a>.
        </span>
      </label>

      {/* Error Message */}
      {error && (
        <div className="rounded-lg bg-red-500/10 border border-red-500/30 p-4 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
          <p className="text-sm text-red-300">{error}</p>
        </div>
      )}

      {enterprise && quote && <div role="status" className="rounded-xl border border-cyan-400/30 bg-cyan-950/30 p-4">
        <p>{quote.pages} page(s) · {quote.cost} credits · {enterprise.balance >= quote.cost ? `${enterprise.balance - quote.cost} remaining after translation` : "Add credits to continue"}</p>
        {quote.scans > 0 && <p>{quote.scans} page(s) without readable text estimated at 2 credits each.</p>}
        {!enterprise.translator && <p className="mt-2 text-amber-200">Translation is temporarily unavailable. No credits have been used.</p>}
      </div>}
      {/* Translate Button */}
      <button
        onClick={handleTranslate}
        disabled={!file || !privacyConsent || isUploading || sameLanguage || Boolean(enterprise && quote && (!enterprise.translator || quote.cost > enterprise.balance))}
        className="w-full py-4 rounded-xl font-semibold text-slate-950 bg-cyan-400 enabled:hover:bg-cyan-300
          disabled:opacity-60 disabled:cursor-not-allowed
          transition shadow-lg hover:shadow-cyan-500/25
          flex items-center justify-center gap-2"
      >
        {isUploading ? (
          <>
            <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            <span>Processing...</span>
          </>
        ) : (
          <>
            <Zap className="w-5 h-5" />
            <span>{enterprise ? quote ? `Translate PDF · ${quote.cost} credits` : "Check credit cost" : "Preview first page free"}</span>
          </>
        )}
      </button>

    </div>
  );
}
