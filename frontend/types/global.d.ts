
declare global {
    interface ResponseI<T> {
        data: T;
    }

    interface ErrorResponseI {
        message: string;
        title?: string;
    }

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

    interface Window {
        SpeechRecognition: new () => SpeechRecognitionInstance;
        webkitSpeechRecognition: new () => SpeechRecognitionInstance;
    }
}

export { }