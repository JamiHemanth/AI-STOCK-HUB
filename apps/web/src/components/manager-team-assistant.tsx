"use client";

import { useMutation } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { FormEvent, useMemo, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { languageOptions, translate } from "@/lib/i18n";
import type { CopilotAnswer, PerformanceMetric } from "@/lib/types";
import { useUiStore } from "@/store/ui";
import { Icon } from "./icon";
import { ThemedSelect } from "./themed-select";

type Message = {
  role: "user" | "assistant";
  content: string;
  evidence?: CopilotAnswer["evidence"];
};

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

export function ManagerTeamAssistant({
  branchId,
  branchName,
  periodStart,
  periodEnd,
  employees,
}: {
  branchId?: string;
  branchName?: string;
  periodStart: string;
  periodEnd: string;
  employees: PerformanceMetric[];
}) {
  const language = useUiStore((state) => state.language);
  const [question, setQuestion] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const recognition = useRef<Recognition | null>(null);
  const speechLocale =
    languageOptions.find((option) => option.code === language)?.speechLocale ??
    "en-IN";
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        `I can analyze employee sales and targets for ${branchName ?? "your assigned branch"}. ` +
        "Select an employee for an individual answer, or ask about the whole team.",
    },
  ]);

  const selectedEmployee = useMemo(
    () => employees.find((employee) => employee.user_id === employeeId),
    [employeeId, employees],
  );
  const assistant = useMutation({
    mutationFn: ({ prompt, history }: { prompt: string; history: Message[] }) =>
      api<CopilotAnswer>("/workforce/copilot/manager", {
        method: "POST",
        body: JSON.stringify({
          question: prompt,
          period_start: periodStart,
          period_end: periodEnd,
          branch_id: branchId,
          language,
          history: history.slice(-10).map(({ role, content }) => ({ role, content })),
        }),
      }),
    onSuccess: (answer) => {
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: answer.answer,
          evidence: answer.evidence,
        },
      ]);
    },
  });

  async function ask(event?: FormEvent) {
    event?.preventDefault();
    let prompt = question.trim();
    if (!prompt && selectedEmployee) {
      prompt = `Summarize ${selectedEmployee.display_name} (${selectedEmployee.employee_number}) sales and targets.`;
    }
    if (!prompt || assistant.isPending) return;
    const history = messages;
    setMessages((current) => [...current, { role: "user", content: prompt }]);
    setQuestion("");
    await assistant.mutateAsync({ prompt, history });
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
      setQuestion(
        Array.from(event.results)
          .map((result) => result[0]?.transcript ?? "")
          .join(" "),
      );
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

  function readLatestAnswer() {
    const latestAnswer = [...messages]
      .reverse()
      .find((message) => message.role === "assistant");
    if (!latestAnswer) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(latestAnswer.content);
    utterance.lang = speechLocale;
    utterance.rate = 0.96;
    window.speechSynthesis.speak(utterance);
  }

  const suggestions =
    assistant.data?.suggestions ?? [
      "Who is leading this branch?",
      "Which employees are below target?",
      "Summarize the branch team's sales and targets.",
    ];

  return (
    <article className="noise relative flex min-h-[680px] flex-col overflow-hidden rounded-[1.8rem] border border-orange-400/20 bg-gradient-to-br from-[#4d1a0e] via-[#24110d] to-[#110c0a]">
      <div className="panel-header flex-wrap border-white/10">
        <div className="flex items-center gap-3">
          <span className="relative grid h-11 w-11 place-items-center rounded-2xl bg-orange-100 text-[#371008]">
            <Icon name="spark" />
            <span className="absolute -right-1 -top-1 h-3 w-3 animate-pulse rounded-full border-2 border-[#45170d] bg-[var(--success)]" />
          </span>
          <div>
            <p className="text-sm font-black">Manager team intelligence</p>
            <p className="mt-1 text-[10px] text-orange-100/50">
              Branch-scoped employee sales and target assistant
            </p>
          </div>
        </div>
        <span className="chip">
          <Icon name="shield" size={12} /> {branchName ?? "Assigned branch"}
        </span>
      </div>

      <div className="border-b border-white/10 p-4">
        <ThemedSelect
          value={employeeId}
          onValueChange={(nextEmployeeId) => {
            setEmployeeId(nextEmployeeId);
            const employee = employees.find((item) => item.user_id === nextEmployeeId);
            if (employee) {
              setQuestion(
                `Summarize ${employee.display_name} (${employee.employee_number}) sales and targets.`,
              );
            }
          }}
          ariaLabel="Choose an employee for AI analysis"
          placeholder="Choose an employee"
          options={[
            {
              value: "",
              label: "Whole branch team",
              description: "Compare every employee in this branch",
            },
            ...employees.map((employee) => ({
              value: employee.user_id,
              label: employee.display_name,
              description: `${employee.employee_number} · Rank #${employee.rank} · ${employee.overall_attainment}% target`,
            })),
          ]}
        />
      </div>

      <div className="max-h-[350px] flex-1 space-y-3 overflow-y-auto p-5">
        <AnimatePresence initial={false}>
          {messages.map((message, index) => (
            <motion.div
              key={`${message.role}-${index}`}
              className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
            >
              <div
                className={`max-w-[92%] rounded-2xl p-4 ${
                  message.role === "user"
                    ? "rounded-br-md bg-[var(--brand)] text-white"
                    : "rounded-bl-md border border-white/10 bg-black/25"
                }`}
              >
                <p className="text-xs font-semibold leading-5">{message.content}</p>
                {message.evidence && message.evidence.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {message.evidence.map((item) => (
                      <span className="chip bg-white/[.04] text-[9px]" key={item.label}>
                        {item.label}: {item.value}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {assistant.isPending && (
          <div className="flex items-center gap-2 text-xs text-orange-100/50">
            <motion.span
              className="h-2 w-2 rounded-full bg-orange-200"
              animate={{ opacity: [0.25, 1, 0.25] }}
              transition={{ duration: 1, repeat: Infinity }}
            />
            Verifying branch access, sales, and targets…
          </div>
        )}
      </div>

      <div className="border-t border-white/10 p-5">
        <div className="mb-3 flex gap-2 overflow-x-auto pb-1">
          {suggestions.map((suggestion) => (
            <button
              type="button"
              className="chip min-w-fit text-[9px] transition-colors hover:border-orange-200/30 hover:text-orange-100"
              key={suggestion}
              onClick={() => setQuestion(suggestion)}
            >
              {suggestion}
            </button>
          ))}
        </div>
        <form className="flex items-end gap-2" onSubmit={ask}>
          <div className="relative flex-1">
            <textarea
              className="field min-h-[72px] w-full resize-none pr-14 text-xs"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Ask about an employee's sales, rank, or target progress…"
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
              aria-label={listening ? "Stop listening" : "Ask with voice"}
            >
              <Icon name="mic" size={15} />
            </button>
          </div>
          <button
            className="button-primary h-[72px] w-[72px] shrink-0 p-0"
            disabled={!question.trim() || assistant.isPending}
            aria-label="Ask manager team assistant"
          >
            <Icon name="arrow" />
          </button>
        </form>
        <button
          type="button"
          className="button-secondary mt-3 py-2 text-[9px]"
          onClick={readLatestAnswer}
        >
          <Icon name="speaker" size={13} />
          {translate(language, "readAnswer")}
        </button>
        {voiceError && (
          <p className="mt-2 text-[10px] text-[var(--danger)]">{voiceError}</p>
        )}
        {assistant.error && (
          <p className="mt-2 text-[10px] text-[var(--danger)]">
            {assistant.error instanceof ApiError
              ? assistant.error.message
              : "The team assistant could not answer."}
          </p>
        )}
        <p className="mt-3 text-[9px] leading-4 text-orange-100/35">
          Evidence period: {periodStart} to {periodEnd}. Answers are limited to this
          branch&apos;s employees, completed sales, and manager-set targets.
        </p>
      </div>
    </article>
  );
}
