"use client";

import { useCallback, useEffect, useRef } from "react";
import { useVoiceChatStore } from "../store";

interface SpeechRecognitionEvent extends Event {
    resultIndex: number;
    results: SpeechRecognitionResultList;
}

interface SpeechRecognitionInstance extends EventTarget {
    continuous: boolean;
    interimResults: boolean;
    lang: string;
    start(): void;
    stop(): void;
    abort(): void;
    onresult: ((event: SpeechRecognitionEvent) => void) | null;
    onend: (() => void) | null;
    onerror: ((event: Event & { error: string }) => void) | null;
    onstart: (() => void) | null;
}

declare global {
    interface Window {
        SpeechRecognition: new () => SpeechRecognitionInstance;
        webkitSpeechRecognition: new () => SpeechRecognitionInstance;
    }
}

export function useSpeechRecognition(onFinalTranscript: (text: string) => void) {
    const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
    const isActiveRef = useRef(false);
    const onFinalRef = useRef(onFinalTranscript);
    onFinalRef.current = onFinalTranscript;

    const {
        isMuted,
        isCallActive,
        isListening,
        setIsListening,
        setCurrentTranscript,
    } = useVoiceChatStore();

    const stopRecognition = useCallback(() => {
        isActiveRef.current = false;
        if (recognitionRef.current) {
            recognitionRef.current.onend = null;
            recognitionRef.current.onresult = null;
            recognitionRef.current.onerror = null;
            recognitionRef.current.onstart = null;
            recognitionRef.current.abort();
            recognitionRef.current = null;
        }
        setIsListening(false);
        setCurrentTranscript("");
    }, [setIsListening, setCurrentTranscript]);

    const startRecognition = useCallback(() => {
        const SpeechRecognitionAPI =
            window.SpeechRecognition || window.webkitSpeechRecognition;

        if (!SpeechRecognitionAPI) {
            console.warn("Speech Recognition API not supported in this browser.");
            return;
        }

        // Clean up any existing instance
        if (recognitionRef.current) {
            recognitionRef.current.abort();
        }

        const recognition = new SpeechRecognitionAPI();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = "en-US";

        recognition.onstart = () => {
            setIsListening(true);
        };

        recognition.onresult = (event: SpeechRecognitionEvent) => {
            let interimTranscript = "";
            let finalTranscript = "";

            for (let i = event.resultIndex; i < event.results.length; i++) {
                const transcript = event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                    finalTranscript += transcript;
                } else {
                    interimTranscript += transcript;
                }
            }

            if (interimTranscript) {
                setCurrentTranscript(interimTranscript);
            }

            if (finalTranscript) {
                onFinalRef.current(finalTranscript.trim());
                setCurrentTranscript("");
            }
        };

        recognition.onerror = (event) => {
            // "aborted" and "no-speech" are expected and non-critical
            if (event.error === "aborted" || event.error === "no-speech") {
                return;
            }
            console.error("Speech recognition error:", event.error);
        };

        recognition.onend = () => {
            // Auto-restart if still supposed to be listening
            if (isActiveRef.current) {
                try {
                    recognition.start();
                } catch {
                    // May fail if already started; ignore
                }
            } else {
                setIsListening(false);
            }
        };

        recognitionRef.current = recognition;
        isActiveRef.current = true;

        try {
            recognition.start();
        } catch {
            console.error("Failed to start speech recognition");
        }
    }, [setIsListening, setCurrentTranscript]);

    // Start/stop based on call state and mute
    useEffect(() => {
        if (isCallActive && !isMuted) {
            startRecognition();
        } else {
            stopRecognition();
        }

        return () => {
            stopRecognition();
        };
    }, [isCallActive, isMuted, startRecognition, stopRecognition]);

    return { isListening, isSupported: typeof window !== "undefined" && !!(window.SpeechRecognition || window.webkitSpeechRecognition) };
}
