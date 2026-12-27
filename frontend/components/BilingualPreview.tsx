"use client";

import { useEffect, useRef, useState } from "react";
import { ExternalLink, FileText } from "lucide-react";
import { reportSiteError, trackSiteInteraction } from "@/lib/analytics";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "https://lipitranslate-api-500686400179.us-central1.run.app";

interface Props {
  jobId: string;
  targetLanguage: string;
  isPreview?: boolean;
}

export default function BilingualPreview({ jobId, targetLanguage, isPreview = false }: Props) {
  const [activeTab, setActiveTab] = useState<"side-by-side" | "original" | "translated">("side-by-side");
  const previewStartedAtRef = useRef<number | null>(null);
  const renderedRef = useRef({ original: false, translated: false });
  const visibleRef = useRef({ original: false, translated: false });
  const [failed, setFailed] = useState<string[]>([]);
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    previewStartedAtRef.current = Date.now();
    renderedRef.current = { original: false, translated: false };
    visibleRef.current = { original: false, translated: false };
    setFailed([]);
  }, [jobId, isPreview]);

  const reportRendered = (kind: "original" | "translated") => {
    if (renderedRef.current[kind]) return;
    renderedRef.current[kind] = true;
    trackSiteInteraction(kind === "original" ? "preview_rendered_original" : "preview_rendered_translated", {
      jobId,
      renderState: isPreview ? "browser_image_loaded" : "browser_pdf_loaded",
      elapsedMs: Date.now() - (previewStartedAtRef.current ?? Date.now()),
    });
  };

  useEffect(() => {
    if (!isPreview) return;
    const checkVisibility = () => {
      if (document.visibilityState !== "visible") return;
      for (const kind of ["original", "translated"] as const) {
        const image = document.getElementById(`preview-${kind}`) as HTMLImageElement | null;
        if (!image?.naturalWidth || visibleRef.current[kind]) continue;
        const bounds = image.getBoundingClientRect();
        if (bounds.bottom <= 0 || bounds.top >= window.innerHeight) continue;
        visibleRef.current[kind] = true;
        trackSiteInteraction(kind === "original" ? "preview_visible_original" : "preview_visible_translated", {
          jobId, renderState: "visible_after_browser_load",
          elapsedMs: Date.now() - (previewStartedAtRef.current ?? Date.now()),
        });
      }
    };
    const observer = new IntersectionObserver(checkVisibility);
    document.querySelectorAll("img[data-preview]").forEach(el => observer.observe(el));
    document.addEventListener("visibilitychange", checkVisibility);
    document.addEventListener("load", checkVisibility, true);
    checkVisibility();
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", checkVisibility);
      document.removeEventListener("load", checkVisibility, true);
    };
  }, [activeTab, jobId, isPreview, retry, failed]);

  const firstPage = (kind: "original" | "translated") => {
    if (failed.includes(kind)) return (
      <button className="p-5 underline" onClick={() => {
        setFailed(failed.filter(item => item !== kind));
        setRetry(retry + 1);
      }}>Retry {kind} preview</button>
    );
    return (
      <img id={`preview-${kind}`} data-preview alt={`${kind} PDF, page 1`}
        className="block w-full h-auto"
        src={`${API_BASE}/api/preview/image/${kind}/${jobId}?retry=${retry}`}
        onLoad={() => reportRendered(kind)}
        onError={() => {
          setFailed(previous => [...previous, kind]);
          reportRenderError(kind);
        }}
      />
    );
  };

  const reportRenderError = (kind: "original" | "translated") => {
    reportSiteError(new Error(`${kind} preview failed to load`), "preview_render");
    trackSiteInteraction("preview_render_error", { jobId });
  };

  // Use preview endpoints instead of download endpoints
  const originalUrl = `${API_BASE}/api/preview/original/${jobId}`;
  // Once payment is complete the normal translated endpoint serves the
  // generated paid PDF. It also supports older completed jobs whose metadata
  // predates the dedicated paid-output marker.
  const translatedUrl = isPreview
    ? `${API_BASE}/api/preview/translated/${jobId}?version=preview`
    : `${API_BASE}/api/preview/translated/${jobId}?version=paid`;

  const changeView = (view: "side-by-side" | "original" | "translated") => {
    setActiveTab(view);
    trackSiteInteraction("preview_tab_changed", { jobId });
  };

  useEffect(() => {
    if (!isPreview) return;
    void fetch(`${API_BASE}/api/payment/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: jobId, event: "preview_viewed" }),
    });
  }, [isPreview, jobId]);

  // Debug log
  console.log("🔍 Preview URLs:", { originalUrl, translatedUrl });

  return (
    <div className="space-y-4">
      
      {/* View Toggle Tabs */}
      <div className="flex justify-center gap-2 flex-wrap">
        <button
          onClick={() => changeView("side-by-side")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
            activeTab === "side-by-side"
              ? "bg-cyan-600 text-white"
              : "bg-white/5 text-gray-400 hover:bg-white/10"
          }`}
        >
          Side-by-Side
        </button> 
        <button
          onClick={() => changeView("original")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
            activeTab === "original"
              ? "bg-cyan-600 text-white"
              : "bg-white/5 text-gray-400 hover:bg-white/10"
          }`}
        >
          Original Only
        </button>
        <button
          onClick={() => changeView("translated")}
          className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
            activeTab === "translated"
              ? "bg-cyan-600 text-white"
              : "bg-white/5 text-gray-400 hover:bg-white/10"
          }`}
        >
          Translated Only
        </button>
      </div>

      {/* Mobile PDF viewers are often cramped. Opening the secure inline URL
          in a new tab lets the device's native PDF app handle zooming. */}
      <div className="flex flex-col gap-2 sm:flex-row sm:justify-center">
        <a
          href={originalUrl}
          target="_blank"
          rel="noreferrer"
          onClick={() => trackSiteInteraction("preview_open_original", { jobId })}
          className="inline-flex items-center justify-center gap-2 rounded-lg border border-white/15 bg-white/5 px-4 py-2.5 text-sm font-medium text-gray-200 hover:bg-white/10"
        >
          <ExternalLink className="h-4 w-4" /> Open original full screen
        </a>
        <a
          href={translatedUrl}
          target="_blank"
          rel="noreferrer"
          onClick={() => trackSiteInteraction("preview_open_translated", { jobId })}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-cyan-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-cyan-500"
        >
          <ExternalLink className="h-4 w-4" /> Open translation full screen
        </a>
      </div>

      {/* Preview Container */}
      <div className={`grid gap-4 ${
        activeTab === "side-by-side" ? "grid-cols-1 lg:grid-cols-2" : "grid-cols-1 max-w-4xl mx-auto"
      }`}>
        
        {/* Original PDF */}
        {(activeTab === "side-by-side" || activeTab === "original") && (
          <div className="rounded-xl overflow-hidden border border-white/10 bg-gray-900 shadow-xl">
            
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 bg-white/5 border-b border-white/10">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-gray-400" />
                <span className="text-sm font-medium text-gray-300">
                  Original Document
                </span>
              </div>
            </div>

            {/* PDF Viewer */}
            {isPreview ? firstPage("original") : (
              <div className="relative bg-gray-800 h-[600px]">
              <iframe
                src={originalUrl}
                className="w-full h-full border-0"
                title="Original PDF"
                onLoad={() => reportRendered("original")}
                onError={() => reportRenderError("original")}
              />
              </div>
            )}
          </div>
        )}

        {/* Translated PDF */}
        {(activeTab === "side-by-side" || activeTab === "translated") && (
          <div className="rounded-xl overflow-hidden border border-white/10 bg-gray-900 shadow-xl">
            
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 bg-white/5 border-b border-white/10">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-green-400" />
                <span className="text-sm font-medium text-gray-300">
                  Translated Document
                </span>
                <span className="px-2 py-0.5 rounded-full bg-green-500/20 text-green-400 text-xs font-medium">
                  {targetLanguage}
                </span>
              </div>
            </div>

            {/* PDF Viewer */}
            {isPreview ? firstPage("translated") : (
              <div className="relative bg-gray-800 h-[600px]">
              <iframe
                key={translatedUrl}
                src={translatedUrl}
                className="w-full h-full border-0"
                title="Translated PDF"
                onLoad={() => reportRendered("translated")}
                onError={() => reportRenderError("translated")}
              />
              </div>
            )}
          </div>
        )}

      </div>

      {/* Helper Text */}
      <p className="text-center text-xs text-gray-500">
        💡 Tip: Use the tabs above to switch between different views
      </p>

    </div>
  );
}
