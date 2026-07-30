"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { FormEvent, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { languageOptions } from "@/lib/i18n";
import type {
  AssistantConversation,
  AssistantConversationDetail,
  CopilotAnswer,
} from "@/lib/types";
import { useUiStore } from "@/store/ui";
import { Icon } from "./icon";
import { ThemedSelect } from "./themed-select";

type Message = {
  role: "user" | "assistant";
  content: string;
  evidence?: CopilotAnswer["evidence"];
};

type RecognitionEvent = {
  results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }>;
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

export function BusinessAssistant({
  periodStart,
  periodEnd,
  branchId,
  branchName,
}: {
  periodStart: string;
  periodEnd: string;
  branchId?: string;
  branchName?: string;
}) {
  const queryClient = useQueryClient();
  const language = useUiStore((state) => state.language);
  const speechLocale =
    languageOptions.find((option) => option.code === language)?.speechLocale ??
    "en-IN";
  const [question, setQuestion] = useState("");
  const [conversationId, setConversationId] = useState<string>();
  const [listening, setListening] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const recognition = useRef<Recognition | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const audioChunks = useRef<Blob[]>([]);
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        `I’m ready to analyze ${branchName ?? "your authorized business"}. ` +
        "Ask about sales, products, employees, profit, margins, GST, or inventory.",
    },
  ]);
  const conversations = useQuery({
    queryKey: ["assistant-conversations"],
    queryFn: () =>
      api<AssistantConversation[]>("/workforce/copilot/conversations"),
  });
  const loadConversation = useMutation({
    mutationFn: (id: string) =>
      api<AssistantConversationDetail>(`/workforce/copilot/conversations/${id}`),
    onSuccess: (saved) => {
      setConversationId(saved.id);
      setMessages(
        saved.messages.map(({ role, content, evidence }) => ({
          role,
          content,
          evidence,
        })),
      );
    },
  });
  const assistant = useMutation({
    mutationFn: ({
      prompt,
      history,
    }: {
      prompt: string;
      history: Message[];
    }) =>
      api<CopilotAnswer>("/workforce/copilot", {
        method: "POST",
        body: JSON.stringify({
          question: prompt,
          period_start: periodStart,
          period_end: periodEnd,
          branch_id: branchId,
          conversation_id: conversationId,
          language,
          history: history.slice(-10).map(({ role, content }) => ({ role, content })),
        }),
      }),
    onSuccess: (answer) => {
      setConversationId(answer.conversation_id);
      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          content: answer.answer,
          evidence: answer.evidence,
        },
      ]);
      void queryClient.invalidateQueries({ queryKey: ["assistant-conversations"] });
    },
  });

  async function ask(event?: FormEvent) {
    event?.preventDefault();
    const prompt = question.trim();
    if (!prompt || assistant.isPending) return;
    const history = messages;
    setMessages((current) => [...current, { role: "user", content: prompt }]);
    setQuestion("");
    await assistant.mutateAsync({ prompt, history });
  }

  async function startServerRecording() {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setVoiceError("Audio recording is not supported in this browser.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const instance = new MediaRecorder(stream, { mimeType: "audio/webm" });
      recorder.current = instance;
      audioChunks.current = [];
      instance.ondataavailable = (event) => {
        if (event.data.size) audioChunks.current.push(event.data);
      };
      instance.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setListening(false);
        const blob = new Blob(audioChunks.current, { type: "audio/webm" });
        try {
          const result = await api<{ text: string }>("/workforce/copilot/transcribe", {
            method: "POST",
            body: blob,
          });
          setQuestion(result.text);
        } catch (reason) {
          setVoiceError(
            reason instanceof ApiError
              ? reason.message
              : "The recording could not be transcribed.",
          );
        }
      };
      instance.start();
      setListening(true);
    } catch {
      setVoiceError("Microphone access was denied.");
    }
  }

  function startListening() {
    setVoiceError("");
    const recognitionWindow = window as RecognitionWindow;
    const Constructor =
      recognitionWindow.SpeechRecognition ?? recognitionWindow.webkitSpeechRecognition;
    if (!Constructor) {
      void startServerRecording();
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
      setVoiceError("I could not understand the audio. Please try again.");
    };
    instance.onend = () => setListening(false);
    setListening(true);
    instance.start();
  }

  function stopListening() {
    if (recorder.current?.state === "recording") {
      recorder.current.stop();
      recorder.current = null;
      return;
    }
    recognition.current?.stop();
    setListening(false);
  }

  function speak(text: string) {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = speechLocale;
    utterance.rate = 1;
    window.speechSynthesis.speak(utterance);
  }

  const lastAnswer = assistant.data;
  const suggestions =
    lastAnswer?.suggestions ?? [
      "Which product has the highest profit?",
      "Who is my best employee?",
      "Which stock needs attention?",
      "How can I improve branch margin?",
    ];

  return (
    <article className="noise relative flex min-h-[620px] flex-col overflow-hidden rounded-[1.8rem] border border-orange-400/20 bg-gradient-to-br from-[#5f1e0d] to-[#130c0a]">
      <div className="panel-header flex-wrap border-white/10">
        <div className="flex min-w-0 items-center gap-3">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-orange-100 text-[#371008]">
            <Icon name="spark" />
          </span>
          <div>
            <p className="text-sm font-black">StockHub business intelligence</p>
            <p className="text-[10px] text-orange-100/50">
              {lastAnswer?.provider?.includes("ollama")
                ? "Private multi-agent AI · verified branch context"
                : lastAnswer?.provider?.includes("openai")
                  ? "Multi-agent AI · verified branch context"
                  : lastAnswer?.provider?.startsWith("langgraph/")
                    ? "Multi-agent deterministic analytics"
                    : "Verified analytics · authorized business data"}
            </p>
          </div>
        </div>
        <div className="flex w-full min-w-0 flex-wrap items-center gap-2 sm:w-auto sm:flex-nowrap">
          <ThemedSelect
            className="min-w-0 flex-1 sm:max-w-48"
            buttonClassName="min-h-10 py-2 text-[10px]"
            value={conversationId ?? ""}
            onValueChange={(nextConversationId) => {
              const id = nextConversationId || undefined;
              if (id) {
                loadConversation.mutate(id);
              } else {
                setConversationId(undefined);
                setMessages([
                  {
                    role: "assistant",
                    content: `New analysis for ${branchName ?? "your authorized business"}.`,
                  },
                ]);
              }
            }}
            ariaLabel="Saved assistant conversations"
            options={[
              { value: "", label: "New conversation", description: "Start a fresh analysis" },
              ...(conversations.data ?? [])
                .filter((item) => (item.branch_id ?? undefined) === branchId)
                .map((item) => ({
                  value: item.id,
                  label: item.title,
                  description: new Date(item.last_message_at).toLocaleDateString("en-IN"),
                })),
            ]}
          />
          <span className="chip max-w-full overflow-hidden text-ellipsis">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--success)]" />
            {branchName ?? "Authorized scope"}
          </span>
        </div>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto p-5">
        <AnimatePresence initial={false}>
          {messages.map((message, index) => (
            <motion.div
              key={`${message.role}-${index}`}
              className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
            >
              <div
                className={`max-w-[90%] rounded-2xl p-4 ${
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
                {message.role === "assistant" && index > 0 && (
                  <button
                    type="button"
                    className="mt-3 inline-flex items-center gap-1.5 text-[9px] font-black uppercase tracking-wider text-orange-100/50 hover:text-orange-100"
                    onClick={() => speak(message.content)}
                  >
                    <Icon name="speaker" size={12} /> Read answer
                  </button>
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
            Analyzing sales, costs, people, products, and stock…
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
              className="field min-h-[72px] resize-none pr-14 text-xs"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder={`Ask about ${branchName ?? "your authorized scope"}…`}
              maxLength={500}
            />
            <button
              type="button"
              className={`absolute bottom-3 right-3 grid h-9 w-9 place-items-center rounded-full transition-colors ${
                listening
                  ? "animate-pulse-ring bg-[var(--danger)] text-white"
                  : "bg-white/[.07] text-orange-100 hover:bg-white/[.12]"
              }`}
              onClick={listening ? stopListening : startListening}
              title={listening ? "Stop listening" : "Speak your question"}
              aria-label={listening ? "Stop listening" : "Speak your question"}
            >
              <Icon name="mic" size={16} />
            </button>
          </div>
          <button
            className="button-primary h-[72px] w-[72px] shrink-0 p-0"
            disabled={!question.trim() || assistant.isPending}
            aria-label="Ask business assistant"
          >
            <Icon name="arrow" />
          </button>
        </form>
        {listening && (
          <p className="mt-2 text-[10px] font-bold text-[var(--success)]">
            Listening… speak naturally, then press the microphone to stop.
          </p>
        )}
        {(voiceError || assistant.error) && (
          <p className="mt-2 text-[10px] text-[var(--danger)]">
            {voiceError ||
              (assistant.error instanceof ApiError
                ? assistant.error.message
                : "The assistant could not answer.")}
          </p>
        )}
        <p className="mt-3 text-[9px] text-orange-100/35">
          Evidence period: {periodStart} to {periodEnd}. Conversations are securely saved.
          Voice uses browser recognition with secure server transcription as a fallback.
        </p>
      </div>
    </article>
  );
}
