"use client";

import { useCallback, useEffect, useRef } from "react";
import { useVoiceChatStore } from "../store/voiceChat.store";

export interface SpeechRecognitionOptions {
    /** BCP 47 language tag. Defaults to "en-US". */
    lang?: string;
    /** 0–1 minimum confidence to accept a final result. Defaults to 0.6. */
    confidenceThreshold?: number;
    /** Minimum word count to dispatch a transcript. Defaults to 2. */
    minWordCount?: number;
    /** Milliseconds of silence before dispatching accumulated text. Defaults to 800. */
    silenceDebounceMs?: number;
    /** Called with a non-recoverable error code (e.g. "not-allowed", "max-restarts"). */
    onError?: (error: string) => void;
}

const MAX_RESTART_ATTEMPTS = 5;
const MAX_BACKOFF_MS = 3000;

export function useSpeechRecognition(
    onFinalTranscript: (text: string) => void,
    options: SpeechRecognitionOptions = {},
) {
    const {
        lang = "en-US",
        confidenceThreshold = 0.6,
        minWordCount = 2,
        silenceDebounceMs = 800,
        onError,
    } = options;

    const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
    // Stable ref so onend can always call the latest startRecognition
    const startRecognitionRef = useRef<() => void>(() => { });
    const isActiveRef = useRef(false);
    const restartCountRef = useRef(0);
    const restartTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const debounceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const accumulatedRef = useRef("");

    const onFinalRef = useRef(onFinalTranscript);
    const onErrorRef = useRef(onError);
    onFinalRef.current = onFinalTranscript;
    onErrorRef.current = onError;

    const {
        isMuted,
        isCallActive,
        isSpeaking,
        isListening,
        setIsListening,
        setCurrentTranscript,
    } = useVoiceChatStore();

    /** Normalize, gate on word count, then dispatch the accumulated text. */
    const flushTranscript = useCallback(() => {
        if (debounceTimerRef.current) {
            clearTimeout(debounceTimerRef.current);
            debounceTimerRef.current = null;
        }
        const text = accumulatedRef.current.trim();
        accumulatedRef.current = "";
        if (!text) return;
        const wordCount = text.split(/\s+/).filter(Boolean).length;
        if (wordCount < minWordCount) return;
        onFinalRef.current(text);
        setCurrentTranscript("");
    }, [minWordCount, setCurrentTranscript]);

    const stopRecognition = useCallback(() => {
        isActiveRef.current = false;

        if (restartTimerRef.current) {
            clearTimeout(restartTimerRef.current);
            restartTimerRef.current = null;
        }
        if (debounceTimerRef.current) {
            clearTimeout(debounceTimerRef.current);
            debounceTimerRef.current = null;
        }

        accumulatedRef.current = "";

        if (recognitionRef.current) {
            recognitionRef.current.onend = null;
            recognitionRef.current.onresult = null;
            recognitionRef.current.onerror = null;
            recognitionRef.current.onstart = null;
            recognitionRef.current.abort();
            recognitionRef.current = null;
        }

        restartCountRef.current = 0;
        setIsListening(false);
        setCurrentTranscript("");
    }, [setIsListening, setCurrentTranscript]);

    const startRecognition = useCallback(() => {
        // Guard: do not create a second instance if one is already running
        if (recognitionRef.current) return;

        const SpeechRecognitionAPI =
            window.SpeechRecognition || window.webkitSpeechRecognition;

        if (!SpeechRecognitionAPI) {
            console.warn("Speech Recognition API not supported in this browser.");
            return;
        }

        const recognition = new SpeechRecognitionAPI();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = lang;

        recognition.onstart = () => {
            restartCountRef.current = 0;
            setIsListening(true);
        };

        recognition.onresult = (event: SpeechRecognitionEvent) => {
            let interimTranscript = "";
            let finalTranscript = "";

            for (let i = event.resultIndex; i < event.results.length; i++) {
                const result = event.results[i];

                // Pick the alternative with the highest confidence score
                let bestTranscript = result[0].transcript;
                let bestConfidence = result[0].confidence;
                for (let j = 1; j < result.length; j++) {
                    if (result[j].confidence > bestConfidence) {
                        bestConfidence = result[j].confidence;
                        bestTranscript = result[j].transcript;
                    }
                }

                if (result.isFinal) {
                    // Browsers may return 0 for confidence on final results in some engines;
                    // only filter when a meaningful score is actually provided.
                    if (bestConfidence === 0 || bestConfidence >= confidenceThreshold) {
                        finalTranscript += bestTranscript;
                    }
                } else {
                    interimTranscript += bestTranscript;
                }
            }

            if (interimTranscript) {
                setCurrentTranscript(interimTranscript);
            }

            if (finalTranscript) {
                // Normalize whitespace and accumulate
                const normalized = finalTranscript.replace(/\s+/g, " ").trim();
                accumulatedRef.current += (accumulatedRef.current ? " " : "") + normalized;

                // Debounce: wait for a pause before dispatching
                if (debounceTimerRef.current) clearTimeout(debounceTimerRef.current);
                debounceTimerRef.current = setTimeout(flushTranscript, silenceDebounceMs);
            }
        };

        recognition.onerror = (event) => {
            // "aborted" and "no-speech" are expected and non-critical
            if (event.error === "aborted" || event.error === "no-speech") return;
            console.error("Speech recognition error:", event.error);
            onErrorRef.current?.(event.error);
        };

        recognition.onend = () => {
            recognitionRef.current = null;

            if (!isActiveRef.current) {
                setIsListening(false);
                return;
            }

            if (restartCountRef.current >= MAX_RESTART_ATTEMPTS) {
                console.error("Speech recognition: max restart attempts reached.");
                onErrorRef.current?.("max-restarts");
                setIsListening(false);
                return;
            }

            // Exponential backoff capped at MAX_BACKOFF_MS
            const delay = Math.min(200 * 2 ** restartCountRef.current, MAX_BACKOFF_MS);
            restartCountRef.current += 1;

            restartTimerRef.current = setTimeout(() => {
                restartTimerRef.current = null;
                if (isActiveRef.current) startRecognitionRef.current();
            }, delay);
        };

        recognitionRef.current = recognition;
        isActiveRef.current = true;

        try {
            recognition.start();
        } catch {
            console.error("Failed to start speech recognition");
            recognitionRef.current = null;
        }
    }, [lang, confidenceThreshold, silenceDebounceMs, flushTranscript, setIsListening, setCurrentTranscript]);

    // Keep the ref in sync so onend's closure always calls the latest version
    startRecognitionRef.current = startRecognition;

    // Start/stop based on call state, mute, and avatar speaking (echo prevention)
    useEffect(() => {
        if (isCallActive && !isMuted && !isSpeaking) {
            startRecognition();
        } else {
            stopRecognition();
        }

        return () => {
            stopRecognition();
        };
    }, [isCallActive, isMuted, isSpeaking, startRecognition, stopRecognition]);

    return {
        isListening,
        isSupported:
            typeof window !== "undefined" &&
            !!(window.SpeechRecognition || window.webkitSpeechRecognition),
    };
}
