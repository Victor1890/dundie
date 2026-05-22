export interface PayloadOfferConnection {
  sdp: string;
  type: RTCSdpType;
  session_id: string;
}

export interface ResponseOfferConnection extends PayloadOfferConnection {}
