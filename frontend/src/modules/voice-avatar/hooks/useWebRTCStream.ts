"use client";

import { useEffect, useRef, useState } from "react";

import {
  createSignalingService,
  type SignalingService,
} from "@/modules/voice-avatar/libs/signaling";
import { type InboundMessage } from "@/modules/voice-avatar/libs/signaling/interface";

import { useVoiceChatStore } from "../store/voiceChat.store";
import { voiceChatAvatarProvider } from "../services/api";

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

export interface WebRTCStreamOptions {
  onError?: (error: string) => void;
}

export function useWebRTCStream(
  onFinalTranscript: (text: string) => void,
  options: WebRTCStreamOptions = {},
): { isListening: boolean; isConnected: boolean; isSupported: boolean } {
  const { onError } = options;

  // Stable refs for callbacks — avoids stale closures inside async callbacks
  const onFinalTranscriptRef = useRef(onFinalTranscript);
  const onErrorRef = useRef(onError);
  onFinalTranscriptRef.current = onFinalTranscript;
  onErrorRef.current = onError;

  // Session is generated once on mount and never changes
  const sessionId = useRef<string>(crypto.randomUUID());

  // WebRTC / media refs
  const pcRef = useRef<RTCPeerConnection | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const signalingRef = useRef<SignalingService | null>(null);

  const [isConnected, setIsConnected] = useState<boolean>(false);

  const {
    isMuted,
    isCallActive,
    isSpeaking,
    isListening,
    setIsListening,
    setCurrentTranscript,
  } = useVoiceChatStore();

  // ---------------------------------------------------------------------------
  // handleInbound — processes messages arriving from the signaling server
  // ---------------------------------------------------------------------------

  // Defined as a ref so startStream can close over it without becoming stale
  const handleInboundRef = useRef<(msg: InboundMessage) => void>(() => {});

  handleInboundRef.current = (msg: InboundMessage): void => {
    const pc = pcRef.current;

    switch (msg.type) {
      case "webrtc.answer":
        if (pc) {
          console.log("[useWebRTCStream] handleInbound:", msg, pc);
          pc.setRemoteDescription({ type: "answer", sdp: msg.sdp }).catch(
            (err: unknown) => {
              console.error(
                "[useWebRTCStream] setRemoteDescription failed:",
                err,
              );
            },
          );
        }
        break;

      case "webrtc.ice":
        if (pc) {
          pc.addIceCandidate(msg.candidate).catch((err: unknown) => {
            console.error("[useWebRTCStream] addIceCandidate failed:", err);
          });
        }
        break;

      case "transcript.partial":
        setCurrentTranscript(msg.text);
        break;

      case "transcript.final":
        setCurrentTranscript("");
        onFinalTranscriptRef.current(msg.text);
        break;

      case "error":
        onErrorRef.current?.(msg.code);
        break;

      case "response.ready":
        // No-op: server-driven TTS is handled by the existing audio playback path
        break;

      default:
        break;
    }
  };

  // ---------------------------------------------------------------------------
  // startStream
  // ---------------------------------------------------------------------------

  const startStream = async (): Promise<void> => {
    // Prevent double-start
    if (pcRef.current) return;

    try {
      // 1. Acquire microphone
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: 16000,
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
        video: false,
      });
      streamRef.current = stream;

      // 2. Build ICE server list
      const iceServers: RTCIceServer[] = [
        {
          urls:
            process.env.NEXT_PUBLIC_STUN_SERVER ??
            "stun:stun.l.google.com:19302",
        },
      ];
      // const turnUrl = process.env.NEXT_PUBLIC_TURN_SERVER;
      // const turnUsername = process.env.NEXT_PUBLIC_TURN_USERNAME;
      // const turnCredential = process.env.NEXT_PUBLIC_TURN_CREDENTIAL;
      // if (turnUrl) {
      //   iceServers.push({
      //     urls: turnUrl,
      //     username: turnUsername,
      //     credential: turnCredential,
      //   });
      // }

      // 3. Create RTCPeerConnection
      const pc = new RTCPeerConnection({ iceServers });
      pcRef.current = pc;

      // 4. Add audio track
      // pc.addTrack(stream.getAudioTracks()[0], stream);
      for (const track of stream.getTracks()) {
        pc.addTrack(track, stream);
      }

      // 5. Forward local ICE candidates to the server
      // pc.onicecandidate = (e) => {
      //   if (e.candidate) {
      //     signalingRef.current?.send({
      //       type: "webrtc.ice",
      //       candidate: e.candidate.toJSON(),
      //       sessionId: sessionId.current,
      //     });
      //   }
      // };

      // 6. Track connection state
      // pc.onconnectionstatechange = () => {
      //   const connected = pc.connectionState === "connected";
      //   setIsConnected(connected);
      //   setIsListening(connected);
      // };

      // 7. Create and connect signaling service
      // const signaling = createSignalingService((msg) =>
      //   handleInboundRef.current(msg),
      // );
      // signalingRef.current = signaling;
      // signaling.connect();

      // 8. Create SDP offer and send it
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      const { sdp, type } = await voiceChatAvatarProvider.createOfferConnection(
        {
          type: offer.type,
          sdp: offer.sdp!,
        },
      );

      await pc.setRemoteDescription({
        type,
        sdp,
      });

      // signaling.send({
      //   type: "webrtc.offer",
      //   sdp: offer.sdp!,
      //   sessionId: sessionId.current,
      // });
      fetch("");
    } catch (err) {
      const message = err instanceof Error ? err.message : "unknown";
      console.error("[useWebRTCStream] startStream error:", err);
      onErrorRef.current?.(message);
    }
  };

  // ---------------------------------------------------------------------------
  // stopStream
  // ---------------------------------------------------------------------------

  const stopStream = (): void => {
    // Stop all media tracks
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }

    // Close peer connection
    if (pcRef.current) {
      pcRef.current.onicecandidate = null;
      pcRef.current.onconnectionstatechange = null;
      pcRef.current.close();
      pcRef.current = null;
    }

    // Disconnect signaling
    if (signalingRef.current) {
      signalingRef.current.disconnect();
      signalingRef.current = null;
    }

    setIsConnected(false);
    setIsListening(false);
    setCurrentTranscript("");
  };

  // ---------------------------------------------------------------------------
  // Effect: start / stop based on call + mute + speaking state
  // ---------------------------------------------------------------------------

  useEffect(() => {
    if (isCallActive && !isMuted && !isSpeaking) {
      startStream().catch((err: unknown) => {
        const message = err instanceof Error ? err.message : "unknown";
        onErrorRef.current?.(message);
      });
    } else {
      stopStream();
    }

    return () => {
      stopStream();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isCallActive, isMuted, isSpeaking]);

  // ---------------------------------------------------------------------------
  // Effect: hardware mute — toggle the audio track without tearing down the PC
  // ---------------------------------------------------------------------------

  useEffect(() => {
    if (!streamRef.current) return;
    const audioTrack = streamRef.current.getAudioTracks()[0];
    if (audioTrack) {
      audioTrack.enabled = !isMuted;
    }
  }, [isMuted]);

  // ---------------------------------------------------------------------------
  // isSupported
  // ---------------------------------------------------------------------------

  const isSupported =
    typeof window !== "undefined" &&
    !!navigator.mediaDevices &&
    typeof RTCPeerConnection !== "undefined";

  return { isListening, isConnected, isSupported };
}
