"use client";

import { useMutation } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { FormEvent, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import {
  languageOptions,
  translate,
  type AppLanguage,
} from "@/lib/i18n";
import type { CopilotAnswer, CurrentUser } from "@/lib/types";
import { useUiStore } from "@/store/ui";
import { Icon } from "./icon";

type RecognitionEvent = {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
};

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};

type RecognitionWindow = Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};

const prompts: Record<
  AppLanguage,
  { admin: string[]; manager: string[]; employee: string[] }
> = {
  en: {
    admin: [
      "Compare every branch by revenue and profit.",
      "Which branch needs management attention?",
      "Show the strongest product and employee signals.",
    ],
    manager: [
      "Summarize my branch performance.",
      "Which product or employee needs attention?",
      "How can I improve branch margin?",
    ],
    employee: [
      "Summarize my personal performance.",
      "How close am I to my target?",
      "What are my completed sales and units?",
    ],
  },
  hi: {
    admin: [
      "सभी शाखाओं की आय और लाभ की तुलना करें।",
      "किस शाखा को प्रबंधन के ध्यान की आवश्यकता है?",
      "सबसे मजबूत उत्पाद और कर्मचारी संकेत दिखाएँ।",
    ],
    manager: [
      "मेरी शाखा के प्रदर्शन का सारांश दें।",
      "किस उत्पाद या कर्मचारी पर ध्यान देना चाहिए?",
      "मैं शाखा का मार्जिन कैसे सुधार सकता हूँ?",
    ],
    employee: [
      "मेरे व्यक्तिगत प्रदर्शन का सारांश दें।",
      "मैं अपने लक्ष्य के कितना करीब हूँ?",
      "मेरी पूर्ण बिक्री और यूनिट कितनी हैं?",
    ],
  },
  te: {
    admin: [
      "అన్ని బ్రాంచ్‌ల ఆదాయం మరియు లాభాన్ని పోల్చండి.",
      "ఏ బ్రాంచ్‌కు నిర్వహణ దృష్టి అవసరం?",
      "ఉత్తమ ఉత్పత్తి మరియు ఉద్యోగి సంకేతాలను చూపండి.",
    ],
    manager: [
      "నా బ్రాంచ్ పనితీరును సంగ్రహించండి.",
      "ఏ ఉత్పత్తి లేదా ఉద్యోగికి దృష్టి అవసరం?",
      "బ్రాంచ్ మార్జిన్‌ను ఎలా మెరుగుపరచాలి?",
    ],
    employee: [
      "నా వ్యక్తిగత పనితీరును సంగ్రహించండి.",
      "నా లక్ష్యానికి నేను ఎంత దగ్గరగా ఉన్నాను?",
      "నా పూర్తి అమ్మకాలు మరియు యూనిట్లు ఎంత?",
    ],
  },
};

function monthPeriod() {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), 1);
  const end = new Date(now.getFullYear(), now.getMonth() + 1, 0);
  const iso = (value: Date) =>
    `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(
      value.getDate(),
    ).padStart(2, "0")}`;
  return { start: iso(start), end: iso(end) };
}

export function GlobalVoiceAssistant({ user }: { user: CurrentUser }) {
  const language = useUiStore((state) => state.language);
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const recognition = useRef<Recognition | null>(null);
  const period = monthPeriod();
  const isAdmin = user.permissions.includes("branches.all");
  const isManager = user.permissions.includes("performance.read") && !isAdmin;
  const role = isAdmin ? "admin" : isManager ? "manager" : "employee";
  const scopeLabel = translate(
    language,
    isAdmin ? "adminScope" : isManager ? "managerScope" : "personalScope",
  );
  const speechLocale =
    languageOptions.find((option) => option.code === language)?.speechLocale ??
    "en-IN";

  const assistant = useMutation({
    mutationFn: (prompt: string) =>
      api<CopilotAnswer>(
        role === "employee"
          ? "/workforce/copilot/me"
          : role === "manager"
            ? "/workforce/copilot/manager"
            : "/workforce/copilot",
        {
          method: "POST",
          body: JSON.stringify({
            question: prompt,
            period_start: period.start,
            period_end: period.end,
            branch_id: isManager ? user.branch_ids[0] : undefined,
            language,
          }),
        },
      ),
  });

  useEffect(() => {
    function shortcut(event: KeyboardEvent) {
      if (event.altKey && event.key.toLowerCase() === "a") {
        event.preventDefault();
        setOpen((current) => !current);
      }
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);

  async function ask(event?: FormEvent) {
    event?.preventDefault();
    const prompt = question.trim();
    if (!prompt || assistant.isPending) return;
    await assistant.mutateAsync(prompt);
  }

  function startListening() {
    setVoiceError("");
    const recognitionWindow = window as RecognitionWindow;
    const Constructor =
      recognitionWindow.SpeechRecognition ??
      recognitionWindow.webkitSpeechRecognition;
    if (!Constructor) {
      setVoiceError(translate(language, "voiceUnavailable"));
      return;
    }
    const instance = new Constructor();
    recognition.current = instance;
    instance.lang = speechLocale;
    instance.interimResults = true;
    instance.continuous = false;
    instance.onresult = (event) => {
      const transcript = Array.from(event.results)
        .map((result) => result[0]?.transcript ?? "")
        .join(" ");
      setQuestion(transcript);
    };
    instance.onerror = () => {
      setListening(false);
      setVoiceError(translate(language, "voiceUnavailable"));
    };
    instance.onend = () => setListening(false);
    setListening(true);
    instance.start();
  }

  function stopListening() {
    recognition.current?.stop();
    setListening(false);
  }

  function speakAnswer() {
    if (!assistant.data?.answer) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(assistant.data.answer);
    utterance.lang = speechLocale;
    utterance.rate = 0.96;
    window.speechSynthesis.speak(utterance);
  }

  return (
    <>
      <AnimatePresence>
        {open && (
          <motion.aside
            className="glass fixed bottom-24 right-3 z-[70] flex max-h-[min(720px,75vh)] w-[min(430px,calc(100vw-1.5rem))] flex-col overflow-hidden rounded-[1.8rem] border border-orange-400/25 shadow-[0_32px_100px_rgba(0,0,0,.55)] lg:bottom-6 lg:right-6"
            initial={{ opacity: 0, y: 22, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.97 }}
            transition={{ duration: 0.24 }}
            role="dialog"
            aria-label={translate(language, "voiceAssistant")}
          >
            <div className="noise border-b border-white/10 bg-gradient-to-br from-[#5f1e0d] to-[#1a100d] p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="relative grid h-11 w-11 place-items-center rounded-2xl bg-orange-100 text-[#371008]">
                    <Icon name="spark" />
                    <span className="absolute -right-1 -top-1 h-3 w-3 animate-pulse rounded-full border-2 border-[#5f1e0d] bg-[var(--success)]" />
                  </span>
                  <div>
                    <p className="text-sm font-black">
                      {translate(language, "voiceAssistant")}
                    </p>
                    <p className="mt-1 text-[9px] text-orange-100/50">
                      {scopeLabel}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  className="button-ghost min-h-9 p-2"
                  onClick={() => setOpen(false)}
                  aria-label={translate(language, "closeAssistant")}
                >
                  ×
                </button>
              </div>
              <div className="mt-4 flex flex-wrap gap-1.5">
                <span className="chip text-[8px]">Multi-agent verified</span>
                <span className="chip text-[8px]">RBAC scope locked</span>
                <span className="chip text-[8px]">{speechLocale}</span>
              </div>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              <div className="flex flex-wrap gap-2">
                {prompts[language][role].map((prompt) => (
                  <button
                    type="button"
                    className="chip text-left text-[9px] hover:border-orange-300/30"
                    key={prompt}
                    onClick={() => setQuestion(prompt)}
                  >
                    {prompt}
                  </button>
                ))}
              </div>

              {assistant.isPending && (
                <div className="flex items-center gap-2 rounded-2xl border border-orange-200/10 bg-orange-100/[.04] p-4 text-xs text-orange-100/60">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-orange-300" />
                  {translate(language, "thinking")}
                </div>
              )}

              {assistant.data && (
                <motion.div
                  className="rounded-2xl border border-emerald-300/20 bg-emerald-300/[.06] p-4"
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                >
                  <p className="text-xs font-bold leading-6">
                    {assistant.data.answer}
                  </p>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {assistant.data.evidence.map((item) => (
                      <span className="chip text-[8px]" key={item.label}>
                        {item.label}: {item.value}
                      </span>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="button-secondary mt-4 py-2 text-[9px]"
                    onClick={speakAnswer}
                  >
                    <Icon name="speaker" size={13} />
                    {translate(language, "readAnswer")}
                  </button>
                </motion.div>
              )}
            </div>

            <form className="border-t border-white/10 p-4" onSubmit={ask}>
              <div className="relative">
                <textarea
                  className="field min-h-24 resize-none pr-14 text-xs"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  placeholder={translate(language, "askPlaceholder")}
                  maxLength={500}
                />
                <button
                  type="button"
                  className={`absolute bottom-3 right-3 grid h-9 w-9 place-items-center rounded-full ${
                    listening
                      ? "animate-pulse bg-[var(--danger)] text-white"
                      : "bg-white/[.08] text-orange-100"
                  }`}
                  onClick={listening ? stopListening : startListening}
                  aria-label={
                    listening
                      ? translate(language, "listening")
                      : translate(language, "openAssistant")
                  }
                >
                  <Icon name="mic" size={15} />
                </button>
              </div>
              <button
                className="button-primary mt-3 w-full"
                disabled={!question.trim() || assistant.isPending}
              >
                {translate(language, "ask")}
                <Icon name="arrow" />
              </button>
              {(voiceError || assistant.error) && (
                <p className="mt-2 text-[9px] text-[var(--danger)]">
                  {voiceError ||
                    (assistant.error instanceof ApiError
                      ? assistant.error.message
                      : "The copilot could not answer.")}
                </p>
              )}
            </form>
          </motion.aside>
        )}
      </AnimatePresence>

      <motion.button
        type="button"
        className="fixed bottom-24 right-4 z-[65] grid h-16 w-16 place-items-center rounded-full border border-orange-200/30 bg-gradient-to-br from-[#f8683b] to-[#9f2812] text-white shadow-[0_18px_55px_rgba(240,68,29,.4)] lg:bottom-7 lg:right-7"
        onClick={() => setOpen((current) => !current)}
        whileHover={{ scale: 1.06 }}
        whileTap={{ scale: 0.94 }}
        aria-label={
          open
            ? translate(language, "closeAssistant")
            : translate(language, "openAssistant")
        }
        title={`${translate(language, "voiceAssistant")} · Alt+A`}
      >
        <Icon name={open ? "chevron" : "mic"} size={24} />
        {!open && (
          <span className="absolute -right-1 -top-1 h-4 w-4 animate-pulse rounded-full border-2 border-[#17100e] bg-[var(--success)]" />
        )}
      </motion.button>
    </>
  );
}
