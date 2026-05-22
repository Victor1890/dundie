"use client";

import { useEffect, useRef, useState } from "react";

import { WebSocketConnectionManager } from "@/modules/voice-avatar/libs/websocket";

import { voiceChatAvatarProvider } from "../services/api";
import { useVoiceChatStore } from "../store/voiceChat.store";

export interface WebRTCStreamOptions {
  onError?: (error: string) => void;
}

export function useWebRTCStream(
  onFinalTranscript: (text: string) => void,
  options: WebRTCStreamOptions = {},
): { isListening: boolean; isConnected: boolean; isSupported: boolean } {
  const { onError } = options;

  const onFinalTranscriptRef = useRef(onFinalTranscript);
  const onErrorRef = useRef(onError);
  onFinalTranscriptRef.current = onFinalTranscript;
  onErrorRef.current = onError;

  const sessionId = useRef<string>(crypto.randomUUID());
  const pcRef = useRef<RTCPeerConnection | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const websocketManagerRef = useRef<WebSocketConnectionManager | null>(null);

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
  // const handleInboundRef = useRef<(msg: InboundMessage) => void>(() => {});

  // handleInboundRef.current = (msg: InboundMessage): void => {
  //   const pc = pcRef.current;

  //   switch (msg.type) {
  //     case "webrtc.answer":
  //       if (pc) {
  //         console.log("[useWebRTCStream] handleInbound:", msg, pc);
  //         pc.setRemoteDescription({ type: "answer", sdp: msg.sdp }).catch(
  //           (err: unknown) => {
  //             console.error(
  //               "[useWebRTCStream] setRemoteDescription failed:",
  //               err,
  //             );
  //           },
  //         );
  //       }
  //       break;

  //     case "webrtc.ice":
  //       if (pc) {
  //         pc.addIceCandidate(msg.candidate).catch((err: unknown) => {
  //           console.error("[useWebRTCStream] addIceCandidate failed:", err);
  //         });
  //       }
  //       break;

  //     case "transcript.partial":
  //       setCurrentTranscript(msg.text);
  //       break;

  //     case "transcript.final":
  //       setCurrentTranscript("");
  //       onFinalTranscriptRef.current(msg.text);
  //       break;

  //     case "error":
  //       onErrorRef.current?.(msg.code);
  //       break;

  //     case "response.ready":
  //       // No-op: server-driven TTS is handled by the existing audio playback path
  //       break;

  //     default:
  //       break;
  //   }
  // };

  const ensureWebSocketManager = (): WebSocketConnectionManager => {
    if (websocketManagerRef.current) {
      return websocketManagerRef.current;
    }

    const manager = new WebSocketConnectionManager({
      onError: ({ key, error }) => {
        console.error(`[WS:${key}]`, error);
        onErrorRef.current?.(error.message);
      },
    });

    manager.registerEndpoint<string>({
      key: "transcriptions",
      path: `/transcriptions/${sessionId.current}`,
      messageFormat: "text",
      onMessage: (data) => {
        onFinalTranscriptRef.current(data);
        console.log("I'm receiving transcriptions", data);
      },
    });

    // manager.registerEndpoint<ArrayBuffer, ArrayBuffer>({
    //   key: "rawAudio",
    //   path: "/receive_raw_audio",
    //   messageFormat: "binary",
    //   onMessage: (data) => {
    //     console.log("received raw audio", data);
    //   },
    // });

    manager.connectAll();

    websocketManagerRef.current = manager;
    return manager;
  };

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
      await ensureWebSocketManager();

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

      // 5. Track connection state
      pc.onconnectionstatechange = () => {
        const connected = pc.connectionState === "connected";
        setIsConnected(connected);
        setIsListening(connected);
      };

      // 6. Create SDP offer and send it
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      const { sdp, type } = await voiceChatAvatarProvider.createOfferConnection(
        {
          type: offer.type,
          sdp: offer.sdp!,
          session_id: sessionId.current,
        },
      );

      await pc.setRemoteDescription({
        type,
        sdp,
      });
    } catch (err) {
      const message = err instanceof Error ? err.message : "unknown";
      console.error("[useWebRTCStream] startStream error:", err);
      onErrorRef.current?.(message);
    }
  };

  const stopStream = (): void => {
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop();
      }
      streamRef.current = null;
    }

    if (pcRef.current) {
      pcRef.current.onicecandidate = null;
      pcRef.current.onconnectionstatechange = null;
      pcRef.current.close();
      pcRef.current = null;
    }

    if (websocketManagerRef.current) {
      websocketManagerRef.current.disconnectAll("Stopping stream");
      websocketManagerRef.current.destroy();
      websocketManagerRef.current = null;
    }

    setIsConnected(false);
    setIsListening(false);
    setCurrentTranscript("");
  };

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

  const isSupported =
    typeof window !== "undefined" &&
    !!navigator.mediaDevices &&
    typeof RTCPeerConnection !== "undefined";

  return { isListening, isConnected, isSupported };
}
