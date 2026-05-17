export interface PayloadOfferConnection {
  sdp: string;
  type: RTCSdpType;
}

export interface ResponseOfferConnection extends PayloadOfferConnection {}
