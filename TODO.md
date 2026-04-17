# TODO: Speaking Beets - Phase 1

**Goal:** Working prototype where you can speak English to AI responds with voice + captions

**Timeline:** 2-4 weeks (depending on time availability)

---

## COMPLETED
- [x] Choose project name: **Speaking Beets**
- [x] Identify tech stack (LM Studio + CSM or alternative)
- [x] Understand architecture requirements
- [x] Setup Python environment (Python 3.10)

---

## WEEK 1: Environment Setup & Model Testing

### Day 1-2: Local LLM Setup
- [x] Download and install LM Studio
  - [x] Download from https://lmstudio.ai/
  - [x] Install on your machine
- [x] Download LLM model via LM Studio
  - [ ] Option 1: Phi-3-mini-4k-instruct (Q4_K_M) - Recommended
  - [x] Option 2: Llama-3.2-3B (Q4_K_M)
  - [x] Note the download path
- [x] Test model loading in LM Studio
  - [x] Load model in LM Studio interface
  - [x] Send test message: "Hello, help me practice English"
  - [x] Verify response quality
- [ ] Setup llama-cpp-python
  - [ ] Install: pip install llama-cpp-python
  - [ ] Find model path (usually ~/.cache/lm-studio/models/...)
  - [ ] Create test_llm.py to load model directly
  - [ ] Test conversation in Python script
  - [ ] Verify GPU usage (n_gpu_layers=-1)

**Deliverable:** Working Python script that generates text responses using local LLM

---

### Day 3-4: TTS (Text-to-Speech) Setup

**Decision Point:** Choose ONE TTS option:

#### Option A: Edge TTS (Simplest - Recommended for Phase 1)
- [ ] Install Edge TTS: pip install edge-tts
- [ ] Create test_tts.py
- [ ] Test voice generation
- [ ] Listen to output quality
- [ ] Test different voices:
  - [ ] en-US-AriaNeural (female, clear)
  - [ ] en-US-GuyNeural (male, friendly)
  - [ ] en-US-JennyNeural (female, professional)
- [ ] Choose preferred voice for project

**Deliverable:** Script that converts text to natural-sounding speech

---

#### Option B: CSM (Best Quality - More Complex)
- [x] Request HuggingFace access
  - [x] Create account: https://huggingface.co/join
  - [x] Request access: https://huggingface.co/meta-llama/Llama-3.2-1B
  - [x] Request access: https://huggingface.co/sesame/csm-1b
  - [x] Wait for approval (1-2 hours)
- [x] Get HuggingFace token
  - [x] Go to: https://huggingface.co/settings/tokens
  - [x] Create "Read" token
  - [x] Save token securely
- [x] Setup Python 3.11 environment (if not done)
  - [x] python3.11 -m venv .venv
  - [x] Activate venv
  - [x] Upgrade pip
- [ ] Install PyTorch with CUDA
  - [ ] pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
  - [ ] Verify CUDA: python -c "import torch; print(torch.cuda.is_available())"
- [ ] Install dependencies
  - [ ] pip install transformers huggingface-hub safetensors accelerate scipy numpy
- [ ] Clone CSM repository
  - [ ] git clone https://github.com/SesameAILabs/csm.git
  - [ ] Comment out silentcipher in csm/requirements.txt
- [ ] Download CSM models
  - [ ] Run download_and_use_csm.py script
  - [ ] Wait for model download (~5GB)
- [ ] Test CSM generation
  - [ ] Generate test audio
  - [ ] Listen to quality
  - [ ] Verify GPU usage

**Deliverable:** Working CSM setup that generates high-quality speech

---

### Day 5-7: Integration Test

- [ ] Create test_full_pipeline.py
- [ ] Implement basic conversation flow
- [ ] Test script with hardcoded user input
- [ ] Measure latency (time from input to audio output)
- [ ] Debug any issues
- [ ] Document problems and solutions

**Deliverable:** Python script demonstrating full text to text to audio pipeline

---

## WEEK 2: Backend API Development

### Day 1-3: FastAPI Backend

- [ ] Create project structure
- [ ] Install FastAPI dependencies
  - [ ] pip install fastapi uvicorn python-multipart
  - [ ] Create backend/requirements.txt
- [ ] Implement llm_service.py
  - [ ] Load LLM model at startup
  - [ ] Create function: generate_response(user_text, conversation_history)
  - [ ] Manage conversation context (last 5-10 messages)
  - [ ] Handle errors gracefully
- [ ] Implement tts_service.py
  - [ ] If Edge TTS: async function for voice generation
  - [ ] If CSM: load model at startup, create generation function
  - [ ] Return audio bytes
  - [ ] Handle errors
- [ ] Create main.py API endpoints:
  - [ ] POST /chat - Main conversation endpoint
  - [ ] GET /health - Health check
  - [ ] POST /reset - Clear conversation history
  - [ ] GET /voices - List available voices (if applicable)
- [ ] Add CORS middleware for frontend
- [ ] Test API with curl/Postman
  - [ ] Test /health endpoint
  - [ ] Test /chat with sample text
  - [ ] Verify audio is returned correctly
  - [ ] Test error cases (empty input, long input, etc.)

**Deliverable:** Working FastAPI backend that accepts text and returns AI response + audio

---

### Day 4-5: API Optimization

- [ ] Add request validation (Pydantic models)
- [ ] Implement rate limiting (if needed)
- [ ] Add logging
- [ ] Optimize model loading (cache, singleton pattern)
- [ ] Handle concurrent requests
- [ ] Add timeout handling
- [ ] Create .env file for configuration
  - [ ] Model paths
  - [ ] Voice selection
  - [ ] Max conversation length

**Deliverable:** Production-ready backend API

---

## WEEK 3: Frontend Development

### Day 1-2: Basic HTML/JavaScript UI

- [ ] Create frontend/index.html
- [ ] Implement Web Speech API for input
- [ ] Create UI elements:
  - [ ] Record button (Start Speaking)
  - [ ] Status indicator (Listening... / Processing...)
  - [ ] Chat history display
  - [ ] Audio player (auto-play AI responses)
  - [ ] Clear conversation button
- [ ] Implement basic styling (CSS)
  - [ ] Clean, minimal design
  - [ ] Responsive layout
  - [ ] Color scheme (beet-themed?)
  - [ ] Loading animations
- [ ] Connect to backend API
- [ ] Display conversation:
  - [ ] User messages (left/blue)
  - [ ] AI messages (right/purple)
  - [ ] Show timestamps
  - [ ] Auto-scroll to latest message
- [ ] Handle audio playback
  - [ ] Convert hex/base64 to blob
  - [ ] Auto-play AI response
  - [ ] Show audio playing indicator

**Deliverable:** Working web page where you can click, speak, and hear AI response

---

### Day 3-4: UI/UX Improvements

- [ ] Add keyboard shortcuts
  - [ ] Spacebar to start/stop recording
  - [ ] Enter to send (if typing mode added)
  - [ ] Esc to cancel
- [ ] Improve visual feedback
  - [ ] Pulsing animation while listening
  - [ ] Loading spinner while processing
  - [ ] Sound wave visualization (optional)
- [ ] Add settings panel
  - [ ] Select voice (if multiple available)
  - [ ] Adjust speech speed (if TTS supports it)
  - [ ] Toggle auto-play
- [ ] Error handling
  - [ ] Show error messages to user
  - [ ] Retry button on failure
  - [ ] Microphone permission handling
- [ ] Add welcome message
  - [ ] "Hi! I'm Speaking Beets. Click the microphone to practice English!"
  - [ ] Auto-play welcome audio on first load

**Deliverable:** Polished, user-friendly interface

---

### Day 5-7: Testing & Bug Fixes

- [ ] Test on different browsers
  - [ ] Chrome/Edge (primary)
  - [ ] Firefox
  - [ ] Safari (if on Mac)
- [ ] Test microphone permissions
  - [ ] Handle permission denied
  - [ ] Show helpful error message
- [ ] Test conversation flow
  - [ ] Short conversations (2-3 turns)
  - [ ] Long conversations (10+ turns)
  - [ ] Test context retention
- [ ] Test error scenarios
  - [ ] Backend offline
  - [ ] Slow internet
  - [ ] Invalid audio
  - [ ] Long pauses
- [ ] Performance testing
  - [ ] Measure response time
  - [ ] Check memory usage
  - [ ] Test on slower machine (if available)
- [ ] Create bug list and fix critical issues

**Deliverable:** Stable, tested application ready for personal use

---

## WEEK 4: Final Polish & Daily Use

### Day 1-2: Documentation

- [ ] Create README.md
  - [ ] Project description
  - [ ] Setup instructions
  - [ ] How to run
  - [ ] Troubleshooting
- [ ] Create USAGE.md
  - [ ] How to start a conversation
  - [ ] Tips for better practice
  - [ ] Common issues and solutions
- [ ] Document code
  - [ ] Add docstrings to functions
  - [ ] Comment complex logic
  - [ ] Create API documentation
- [ ] Create startup scripts
  - [ ] start_backend.sh / start_backend.ps1
  - [ ] start_frontend.sh / start_frontend.ps1
  - [ ] One-command startup (optional)

**Deliverable:** Well-documented project

---

### Day 3-4: Deployment for Personal Use

- [ ] Create environment setup script
  - [ ] Auto-install dependencies
  - [ ] Check system requirements
  - [ ] Configure paths
- [ ] Simplify startup process
  - [ ] Single command to start both backend and frontend
  - [ ] Auto-open browser
  - [ ] Desktop shortcut (optional)
- [ ] Add conversation history
  - [ ] Save conversations to file (JSON)
  - [ ] View past conversations
  - [ ] Export/import feature
- [ ] Add practice modes (optional)
  - [ ] Free conversation
  - [ ] Specific topics (work, travel, food)
  - [ ] Grammar focus mode

**Deliverable:** Easy-to-use application for daily practice

---

### Day 5-7: Use It Daily!

- [ ] Practice English for 10-15 minutes per day
- [ ] Keep notes on issues/improvements
- [ ] Track what works well
- [ ] Identify missing features
- [ ] Measure progress (subjective: "Do I feel more confident?")

**Deliverable:** Real-world usage experience + feedback for Phase 2

---

## Success Metrics (End of Phase 1)

- [ ] Can speak and hear AI response within 10 seconds
- [ ] Conversation feels natural (not robotic)
- [ ] Captions display correctly for both user and AI
- [ ] Works reliably (90%+ success rate)
- [ ] Easy to start/use (less than 2 commands)
- [ ] Using it at least 3 times per week
- [ ] Feel improvement in English confidence

---

## What to SKIP in Phase 1

- Mobile app (web-only for now)
- User authentication (single user)
- Cloud deployment
- Advanced features (pronunciation scoring, grammar correction)
- Voice cloning
- Multi-language support
- Database (file-based storage is fine)
- Advanced analytics
- Monetization/marketing

---

## Phase 2 Preview (After Phase 1 Works)

- Pronunciation feedback
- Grammar correction
- Conversation topics/scenarios
- Progress tracking
- Better UI/UX
- Mobile support
- Multi-user support (if sharing with friends)
- Advanced voice customization

---

## Notes Section

### Issues Encountered:

(Document problems here as you encounter them)

Example:
- 2024-XX-XX: CUDA out of memory - Solution: Reduced batch size


### Ideas for Improvement:

(Track ideas that come up during development)

Example:
- Add conversation topics dropdown
- Visual feedback for speech recognition


### Time Tracking:

Week 1: ___ hours
Week 2: ___ hours
Week 3: ___ hours
Week 4: ___ hours
Total: ___ hours

---

## Definition of Done (Phase 1)

Phase 1 is complete when:
1. You can click a button and speak English
2. AI responds with natural voice within 10 seconds
3. Both your text and AI's text are visible as captions
4. You've used it for at least 5 conversations
5. It feels helpful for English practice
6. You want to continue using it

---

Good luck, Victor! You've got this!

Start with Day 1 and work through systematically. Don't skip steps!

When you complete items, mark them with [x] and commit your progress!