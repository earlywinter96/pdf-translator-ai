// components/FileUploaderWithPayment.tsx
/**
 * File Uploader with Payment Integration
 * Currently available: Gujarati, Hindi, Marathi and English.
 */

"use client";

import { useState, useCallback } from "react";
import { Upload, FileText, Languages, Zap, AlertCircle, LayoutTemplate, ImageIcon, Table2 } from "lucide-react";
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

export default function FileUploaderWithPayment({ onJobCreated, sessionId }: Props) {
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
    const temp = sourceLanguage;
    setSourceLanguage(targetLanguage);
    setTargetLanguage(temp);
  };

  // ============================================================================
  // RENDER
  // ============================================================================

  return (
    <div className="space-y-6">
      
      {/* Header */}
      <div className="text-center space-y-3">
        <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-gradient-to-r from-cyan-500/10 to-indigo-500/10 border border-cyan-500/20">
          <Zap className="w-4 h-4 text-cyan-400" />
          <span className="text-sm text-cyan-300 font-medium">
            Powered by Sarvam AI
          </span>
        </div>
        <h1 className="text-4xl font-bold text-white">
          PDF Translation
        </h1>
        <p className="text-gray-400 max-w-2xl mx-auto">
          Accurate Sarvam AI translation with your original design preserved
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {[
          { icon: LayoutTemplate, title: "Same layout", text: "Headings, spacing and page structure stay in place." },
          { icon: ImageIcon, title: "Images stay", text: "Photos, logos and background artwork are retained." },
          { icon: Table2, title: "Table-aware", text: "Text is placed back inside its original PDF areas." },
        ].map(({ icon: Icon, title, text }) => (
          <div key={title} className="rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-4">
            <Icon className="mb-2 h-5 w-5 text-cyan-400" />
            <p className="text-sm font-semibold text-white">{title}</p>
            <p className="mt-1 text-xs leading-relaxed text-gray-400">{text}</p>
          </div>
        ))}
      </div>

      {/* Language Selection */}
      <div className="rounded-2xl bg-gradient-to-br from-white/5 to-white/10 border border-white/10 p-6 space-y-4">
        <div className="flex items-center gap-2 text-white font-medium">
          <Languages className="w-5 h-5 text-cyan-400" />
          <span>Translation Settings</span>
        </div>

        <div className="grid md:grid-cols-3 gap-4 items-end">
          {/* Source Language */}
          <div className="space-y-2">
            <label className="text-sm text-gray-400">From</label>
            <select
              value={sourceLanguage}
              onChange={(e) => setSourceLanguage(e.target.value)}
              className="w-full px-4 py-3 rounded-lg bg-white/5 border border-white/10 text-white focus:border-cyan-500 focus:outline-none transition"
            >
              <optgroup label="Primary Languages">
                {PRIMARY_LANGUAGES.map(lang => (
                  <option key={lang} value={lang}>
                    {SUPPORTED_LANGUAGES[lang as keyof typeof SUPPORTED_LANGUAGES].name}
                  </option>
                ))}
              </optgroup>
              
              
            </select>
            
          </div>

          {/* Swap Button */}
          <div className="flex justify-center">
            <button
              onClick={swapLanguages}
              className="p-3 rounded-lg bg-white/5 border border-white/10 hover:bg-white/10 transition group"
              title="Swap languages"
            >
              <svg
                className="w-5 h-5 text-gray-400 group-hover:text-cyan-400 transition"
                fill="none"
                viewBox="0 0 24 24"
                stroke="currentColor"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M7 16V4m0 0L3 8m4-4l4 4m6 0v12m0 0l4-4m-4 4l-4-4"
                />
              </svg>
            </button>
          </div>

          {/* Target Language */}
          <div className="space-y-2">
            <label className="text-sm text-gray-400">To</label>
            <select
              value={targetLanguage}
              onChange={(e) => setTargetLanguage(e.target.value)}
              className="w-full px-4 py-3 rounded-lg bg-white/5 border border-white/10 text-white focus:border-cyan-500 focus:outline-none transition"
            >
              <optgroup label="Primary Languages">
                {PRIMARY_LANGUAGES.map(lang => (
                  <option key={lang} value={lang}>
                    {SUPPORTED_LANGUAGES[lang as keyof typeof SUPPORTED_LANGUAGES].name}
                  </option>
                ))}
              </optgroup>
              
            </select>
          </div>
        </div>

        {sameLanguage && (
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

        {/* Translation Mode */}
        <div className="space-y-2">
          <label className="text-sm text-gray-400">Translation Style</label>
          <div className="flex gap-2">
            <button
              onClick={() => setTranslationMode("formal")}
              className={`flex-1 px-4 py-2 rounded-lg transition ${
                translationMode === "formal"
                  ? "bg-cyan-500/20 border-2 border-cyan-500 text-cyan-300"
                  : "bg-white/5 border border-white/10 text-gray-400 hover:bg-white/10"
              }`}
            >
              Formal
            </button>
            <button
              onClick={() => setTranslationMode("general")}
              className={`flex-1 px-4 py-2 rounded-lg transition ${
                translationMode === "general"
                  ? "bg-cyan-500/20 border-2 border-cyan-500 text-cyan-300"
                  : "bg-white/5 border border-white/10 text-gray-400 hover:bg-white/10"
              }`}
            >
              General
            </button>
            <button
              onClick={() => setTranslationMode("casual")}
              className={`flex-1 px-4 py-2 rounded-lg transition ${
                translationMode === "casual"
                  ? "bg-cyan-500/20 border-2 border-cyan-500 text-cyan-300"
                  : "bg-white/5 border border-white/10 text-gray-400 hover:bg-white/10"
              }`}
            >
              Casual
            </button>
          </div>
          <p className="text-xs text-gray-400" role="note">
            {translationMode === "formal" &&
              "Best for legal, government and official documents. Sarvam preserves names, dates, seals, tables and formal wording."}
            {translationMode === "general" &&
              "Best for textbooks, student books and study notes. Sarvam preserves headings, lists, tables and readable structure."}
            {translationMode === "casual" &&
              "Best for informal books and personal notes. Sarvam uses natural, easy-to-read language while preserving the full layout."}
          </p>
          <p className="text-[11px] text-cyan-200/70">
            Sarvam’s OCR/layout parsing is added only for scanned or low-text PDFs; ordinary PDFs use the faster direct document-translation path.
          </p>
        </div>
      </div>

      {/* File Upload */}
      <div
        {...getRootProps()}
        className={`
          relative rounded-2xl border-2 border-dashed p-12 text-center cursor-pointer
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
          <div className="space-y-3">
            <FileText className="w-12 h-12 mx-auto text-green-400" />
            <div>
              <p className="text-white font-medium">{file.name}</p>
              <p className="text-sm text-gray-400">
                {(file.size / 1024 / 1024).toFixed(2)} MB
              </p>
            </div>
            <p className="text-xs text-gray-500">
              Click or drag to replace
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            <Upload className="w-12 h-12 mx-auto text-gray-400" />
            <div>
              <p className="text-white font-medium">
                {isDragActive ? "Drop your PDF here" : "Upload PDF"}
              </p>
              <p className="text-sm text-gray-400 mt-1">
                Click to browse or drag and drop
              </p>
            </div>
            <p className="text-xs text-gray-500">
              Maximum file size: {MAX_FILE_SIZE_MB}MB
            </p>
          </div>
        )}
      </div>

      <p className="text-center text-xs text-gray-500">
        Best results with digital PDFs. Scanned or image-only documents use the compatible text-output mode.
      </p>

      <label className="flex items-start gap-3 rounded-lg border border-white/10 bg-white/5 p-4 text-left text-sm text-gray-300">
        <input
          type="checkbox"
          checked={privacyConsent}
          onChange={(event) => setPrivacyConsent(event.target.checked)}
          className="mt-1 h-4 w-4 accent-cyan-500"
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

      {/* Translate Button */}
      <button
        onClick={handleTranslate}
        disabled={!file || !privacyConsent || isUploading || sameLanguage}
        className="w-full py-4 rounded-xl font-semibold text-white
          bg-gradient-to-r from-indigo-600 to-cyan-600
          hover:from-indigo-500 hover:to-cyan-500
          disabled:opacity-50 disabled:cursor-not-allowed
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
            <span>Create 1-Page Free Preview</span>
          </>
        )}
      </button>

    </div>
  );
}
