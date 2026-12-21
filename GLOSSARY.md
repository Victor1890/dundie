# Dundie

A voice assistant where a learner practises English by talking to Eimy, an AI teacher.

## Language

**Eimy**:
The AI teacher the learner talks to. Defined by a persona prompt and a voice.
_Avoid_: bot, agent, assistant

**Learner**:
The person practising English.
_Avoid_: user, student

**Call**:
One live voice connection between a learner and Eimy, from Start Call to hang up.
_Avoid_: session, chat

**Conversation**:
The model's running state during one call, including everything it has heard and said. Only one exists at a time.
_Avoid_: session, context

**Utterance**:
One continuous stretch of speech by the learner or by Eimy. It ends after a short quiet.
_Avoid_: turn, reply, message

**Model server**:
The separate local program that holds the duplex model and runs the conversation.
_Avoid_: backend, engine

**Relay**:
The part of Dundie's backend that carries audio and events between the browser and the model server.
_Avoid_: proxy, bridge

**Orb**:
Eimy's animated avatar on the call screen. Its core pulses with Eimy's voice. Its rings follow the learner's voice while listening and become sound waves of Eimy's voice while she speaks. Its color never changes.
_Avoid_: aurora, blob, avatar circle

**Grammar Lab**:
The panel that shows corrections and vocabulary suggestions for what the learner said.
_Avoid_: insights, feedback panel
