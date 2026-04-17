export interface ChatMessage {
    id: string;
    text: string;
    sender: "user" | "caller";
    timestamp: Date;
    isTyping?: boolean;
}
