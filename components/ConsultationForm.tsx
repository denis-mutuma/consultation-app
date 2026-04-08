"use client";

import { useState, FormEvent, useEffect, useCallback } from "react";
import { useAuth } from "@clerk/nextjs";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { fetchEventSource } from "@microsoft/fetch-event-source";
import { apiUrl } from "@/lib/api";

type TemplateKey = "visit_summary" | "soap_note";
type DetailLevel = "brief" | "standard" | "detailed";

type Row = {
  id: string;
  patient_name: string;
  date_of_visit: string;
  created_at: string;
  template_key: string;
  detail_level: string;
  preview: string;
};

export default function ConsultationForm() {
  const { getToken, isLoaded } = useAuth();

  const [patientName, setPatientName] = useState("");
  const [visitDate, setVisitDate] = useState(
    () => new Date().toISOString().slice(0, 10)
  );
  const [notes, setNotes] = useState("");
  const [templateKey, setTemplateKey] = useState<TemplateKey>("visit_summary");
  const [detailLevel, setDetailLevel] = useState<DetailLevel>("standard");

  const [output, setOutput] = useState("");
  const [loading, setLoading] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);

  const [history, setHistory] = useState<Row[]>([]);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    const jwt = await getToken();
    if (!jwt) return;
    setHistoryError(null);
    const res = await fetch(apiUrl("/api/consultations"), {
      headers: { Authorization: `Bearer ${jwt}` },
    });
    if (!res.ok) {
      setHistoryError("Could not load history");
      return;
    }
    setHistory((await res.json()) as Row[]);
  }, [getToken]);

  useEffect(() => {
    if (!isLoaded) return;
    const t = window.setTimeout(() => void loadHistory(), 0);
    return () => window.clearTimeout(t);
  }, [isLoaded, loadHistory]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setOutput("");
    setStreamError(null);
    setLoading(true);

    const jwt = await getToken();
    if (!jwt) {
      setStreamError("Authentication required");
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    let buffer = "";

    await fetchEventSource(apiUrl("/api/consultation"), {
      signal: controller.signal,
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${jwt}`,
      },
      body: JSON.stringify({
        patient_name: patientName,
        date_of_visit: visitDate,
        notes,
        template_key: templateKey,
        detail_level: detailLevel,
      }),
      async onopen(response) {
        const ct = response.headers.get("content-type");
        if (
          response.ok &&
          ct?.toLowerCase().startsWith("text/event-stream")
        ) {
          return;
        }
        if (response.ok && !ct?.toLowerCase().startsWith("text/event-stream")) {
          setStreamError("Unexpected response from server");
          setLoading(false);
          controller.abort();
          return;
        }
        const text = await response.text().catch(() => "");
        setStreamError(text || `Generation failed (${response.status})`);
        setLoading(false);
        controller.abort();
      },
      onmessage(ev) {
        buffer += ev.data;
        setOutput(buffer);
      },
      onclose() {
        setLoading(false);
        void loadHistory();
      },
      onerror(err) {
        console.error("SSE error:", err);
        if (!controller.signal.aborted) {
          setStreamError("Connection error while generating");
        }
        controller.abort();
        setLoading(false);
      },
    });
  }

  async function openConsultation(id: string) {
    const jwt = await getToken();
    if (!jwt) return;
    setHistoryError(null);
    setStreamError(null);
    const res = await fetch(apiUrl(`/api/consultations/${id}`), {
      headers: { Authorization: `Bearer ${jwt}` },
    });
    if (!res.ok) {
      setHistoryError("Could not open saved consultation");
      return;
    }
    const d = (await res.json()) as {
      patient_name: string;
      date_of_visit: string;
      notes: string;
      template_key: TemplateKey;
      detail_level: DetailLevel;
      output_markdown: string;
    };
    setPatientName(d.patient_name);
    setVisitDate(d.date_of_visit);
    setNotes(d.notes);
    setTemplateKey(d.template_key);
    setDetailLevel(d.detail_level);
    setOutput(d.output_markdown);
  }

  return (
    <div className="flex flex-col lg:flex-row gap-8 container mx-auto px-4 py-12 max-w-6xl">
      <aside className="lg:w-72 shrink-0 space-y-3">
        <h2 className="text-sm font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wide">
          Recent
        </h2>
        {historyError && (
          <p className="text-sm text-red-600 dark:text-red-400">{historyError}</p>
        )}
        <ul className="space-y-2 max-h-[70vh] overflow-y-auto">
          {history.map((h) => (
            <li key={h.id}>
              <button
                type="button"
                onClick={() => void openConsultation(h.id)}
                className="w-full text-left rounded-lg border border-gray-200 dark:border-gray-600 bg-white dark:bg-gray-800 px-3 py-2 hover:border-blue-400 dark:hover:border-blue-500 transition-colors"
              >
                <div className="font-medium text-gray-900 dark:text-gray-100 truncate">
                  {h.patient_name}
                </div>
                <div className="text-xs text-gray-500 dark:text-gray-400">
                  {h.date_of_visit} · {h.template_key}
                </div>
                <div className="text-xs text-gray-600 dark:text-gray-300 line-clamp-2 mt-1">
                  {h.preview}
                </div>
              </button>
            </li>
          ))}
        </ul>
        {history.length === 0 && !historyError && isLoaded && (
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Saved consultations appear here after you generate a summary.
          </p>
        )}
      </aside>

      <div className="flex-1 min-w-0 max-w-3xl">
        <h1 className="text-4xl font-bold text-gray-900 dark:text-gray-100 mb-8">
          Consultation Notes
        </h1>

        <form
          onSubmit={handleSubmit}
          className="space-y-6 bg-white dark:bg-gray-800 rounded-xl shadow-lg p-8"
        >
          <div className="grid sm:grid-cols-2 gap-4">
            <div className="space-y-2">
              <label
                htmlFor="template"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300"
              >
                Template
              </label>
              <select
                id="template"
                value={templateKey}
                onChange={(e) =>
                  setTemplateKey(e.target.value as TemplateKey)
                }
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg dark:bg-gray-700 dark:text-white"
              >
                <option value="visit_summary">Visit summary</option>
                <option value="soap_note">SOAP note</option>
              </select>
            </div>
            <div className="space-y-2">
              <label
                htmlFor="detail"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300"
              >
                Length
              </label>
              <select
                id="detail"
                value={detailLevel}
                onChange={(e) =>
                  setDetailLevel(e.target.value as DetailLevel)
                }
                className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg dark:bg-gray-700 dark:text-white"
              >
                <option value="brief">Brief</option>
                <option value="standard">Standard</option>
                <option value="detailed">Detailed</option>
              </select>
            </div>
          </div>

          <div className="space-y-2">
            <label
              htmlFor="patient"
              className="block text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Patient Name
            </label>
            <input
              id="patient"
              type="text"
              required
              value={patientName}
              onChange={(e) => setPatientName(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
              placeholder="Patient name"
            />
          </div>

          <div className="space-y-2">
            <label
              htmlFor="date"
              className="block text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Date of Visit
            </label>
            <input
              id="date"
              type="date"
              required
              value={visitDate}
              onChange={(e) => setVisitDate(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
            />
          </div>

          <div className="space-y-2">
            <label
              htmlFor="notes"
              className="block text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Consultation Notes
            </label>
            <textarea
              id="notes"
              required
              rows={8}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent dark:bg-gray-700 dark:text-white"
              placeholder="Enter consultation notes..."
            />
          </div>

          {streamError && (
            <p className="text-sm text-red-600 dark:text-red-400">{streamError}</p>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-blue-400 text-white font-semibold py-3 px-6 rounded-lg transition-colors duration-200"
          >
            {loading ? "Generating…" : "Generate summary"}
          </button>
        </form>

        {output && (
          <section className="mt-8 bg-gray-50 dark:bg-gray-800 rounded-xl shadow-lg p-8">
            <div className="prose prose-blue dark:prose-invert max-w-none">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{output}</ReactMarkdown>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
