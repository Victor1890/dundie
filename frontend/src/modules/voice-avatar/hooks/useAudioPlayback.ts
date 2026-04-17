"use client";

import { useCallback, useRef } from "react";

interface AudioCallbacks {
    handlePlay: () => void;
    handleEnd: () => void;
}

export function useAudioPlayback({ handlePlay, handleEnd }: AudioCallbacks) {
    const audioRef = useRef<HTMLAudioElement | null>(null);
    const objectUrlRef = useRef<string | null>(null);

    const cleanup = useCallback(() => {
        if (objectUrlRef.current) {
            URL.revokeObjectURL(objectUrlRef.current);
            objectUrlRef.current = null;
        }
    }, []);

    const play = useCallback(
        (blob: Blob) => {
            cleanup();

            const url = URL.createObjectURL(blob);
            objectUrlRef.current = url;

            const audio = new Audio(url);
            audioRef.current = audio;

            audio.onplay = () => handlePlay?.();
            audio.onended = () => {
                handleEnd?.();
                cleanup();
            };
            audio.onerror = () => {
                handleEnd?.();
                cleanup();
            };

            audio.play().catch((err) => {
                console.error("Audio playback failed:", err);
                handleEnd?.();
            });
        },
        [handleEnd, handlePlay, cleanup],
    );

    const stop = useCallback(() => {
        if (audioRef.current) {
            audioRef.current.pause();
            audioRef.current.currentTime = 0;
            audioRef.current = null;
        }
        cleanup();
        handleEnd?.();
    }, [handleEnd, cleanup]);

    return { play, stop };
}
