export interface OfferMessage {
  type: "webrtc.offer";
  sdp: string;
  sessionId: string;
}

export interface IceCandidateMessage {
  type: "webrtc.ice";
  candidate: RTCIceCandidateInit;
  sessionId: string;
}

export interface ControlMessage {
  type: "control";
  action: "mute" | "unmute" | "end";
  sessionId: string;
}

export type OutboundMessage =
  | OfferMessage
  | IceCandidateMessage
  | ControlMessage;

// ---------------------------------------------------------------------------
// Inbound message types (server → client)
// ---------------------------------------------------------------------------

export interface AnswerMessage {
  type: "webrtc.answer";
  sdp: string;
  sessionId: string;
}

export interface RemoteIceMessage {
  type: "webrtc.ice";
  candidate: RTCIceCandidateInit;
  sessionId: string;
}

export interface PartialTranscript {
  type: "transcript.partial";
  text: string;
  seq: number;
  sessionId: string;
}

export interface FinalTranscript {
  type: "transcript.final";
  text: string;
  sessionId: string;
}

export interface ResponseReady {
  type: "response.ready";
  text: string;
  audioUrl?: string;
  sessionId: string;
}

export interface ErrorMessage {
  type: "error";
  code: string;
  message: string;
}

export type InboundMessage =
  | AnswerMessage
  | RemoteIceMessage
  | PartialTranscript
  | FinalTranscript
  | ResponseReady
  | ErrorMessage;
