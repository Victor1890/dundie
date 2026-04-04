from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import torch
import torchaudio
import os
import io
import uuid
from pathlib import Path
import tempfile

from generator_offline import load_csm_1b_offline, Segment

# Disable compilation
os.environ["NO_TORCH_COMPILE"] = "1"

# Initialize FastAPI
app = FastAPI(
    title="CSM Speech Generation API",
    description="Text-to-Speech API using CSM model (offline mode)",
    version="1.0.0"
)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables
generator = None
device = None

# Output directory
OUTPUT_DIR = Path("./outputs")
OUTPUT_DIR.mkdir(exist_ok=True)

# Request models
class TTSRequest(BaseModel):
    text: str
    speaker: int = 0
    temperature: float = 0.9
    topk: int = 50
    max_audio_length_ms: int = 10000

class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    device: str
    sample_rate: Optional[int] = None

@app.on_event("startup")
async def startup_event():
    """Load model on startup"""
    global generator, device
    
    print("=" * 60)
    print("CSM Speech API - Starting up...")
    print("=" * 60)
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Device: {device}")
    
    try:
        generator = load_csm_1b_offline(
            csm_path="../download-model/models/csm-1b",
            llama_tokenizer_path=None,  # Auto-detect
            device=device
        )
        print("=" * 60)
        print("✓ API Server Ready!")
        print(f"✓ Listening on: http://0.0.0.0:8000")
        print(f"✓ API Docs: http://localhost:8000/docs")
        print("=" * 60)
    except Exception as e:
        print(f"✗ Failed to load model: {e}")
        print("\nMake sure you have:")
        print("  1. Downloaded CSM model: python download_models.py")
        print("  2. Llama tokenizer in LM Studio or ./local_models/Llama-3.2-1B")
        raise

@app.get("/")
async def root():
    """API information"""
    return {
        "name": "CSM Speech Generation API",
        "version": "1.0.0",
        "status": "online",
        "device": device,
        "sample_rate": generator.sample_rate if generator else None,
        "endpoints": {
            "GET /": "API information",
            "GET /health": "Health check",
            "GET /voices": "List available voice prompts",
            "POST /generate": "Generate speech from text (simple)",
            "POST /generate-with-prompt": "Generate speech with voice prompt",
            "POST /generate-stream": "Generate and stream audio",
            "DELETE /outputs/{filename}": "Delete generated file"
        },
        "documentation": "http://localhost:8000/docs"
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy" if generator is not None else "unhealthy",
        "model_loaded": generator is not None,
        "device": device,
        "sample_rate": generator.sample_rate if generator else None
    }

@app.post("/generate")
async def generate_speech(request: TTSRequest):
    """
    Generate speech from text (simple mode)
    
    **Example Request:**
    ```json
    {
        "text": "Hello, this is a test.",
        "speaker": 0,
        "temperature": 0.9,
        "topk": 50,
        "max_audio_length_ms": 10000
    }
    ```
    
    **Returns:** WAV audio file
    """
    if generator is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if not request.text or len(request.text.strip()) == 0:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    
    try:
        print(f"Generating: '{request.text[:50]}...' (speaker={request.speaker})")
        
        # Generate audio
        audio = generator.generate(
            text=request.text,
            speaker=request.speaker,
            context=[],
            max_audio_length_ms=request.max_audio_length_ms,
            temperature=request.temperature,
            topk=request.topk,
        )
        
        # Save to file
        filename = f"tts_{uuid.uuid4().hex}.wav"
        filepath = OUTPUT_DIR / filename
        
        torchaudio.save(
            str(filepath),
            audio.unsqueeze(0).cpu(),
            generator.sample_rate
        )
        
        print(f"✓ Generated: {filename}")
        
        return FileResponse(
            path=filepath,
            media_type="audio/wav",
            filename=filename,
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except Exception as e:
        print(f"✗ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/generate-with-prompt")
async def generate_with_prompt(
    text: str = Form(..., description="Text to generate"),
    speaker: int = Form(0, description="Speaker ID (0 or 1)"),
    prompt_audio: Optional[UploadFile] = File(None, description="Custom voice audio file"),
    prompt_text: Optional[str] = Form(None, description="Transcript of prompt audio"),
    use_builtin_prompt: Optional[str] = Form(None, description="Built-in prompt: 'a' or 'b'"),
    temperature: float = Form(0.9, description="Sampling temperature (0.1-2.0)"),
    topk: int = Form(50, description="Top-k sampling (1-100)"),
    max_audio_length_ms: int = Form(10000, description="Max audio length in ms"),
):
    """
    Generate speech with a voice prompt
    
    **Three modes:**
    
    1. **Built-in prompt**: Set `use_builtin_prompt` to 'a' or 'b'
    2. **Custom voice**: Upload `prompt_audio` and provide `prompt_text`
    3. **No prompt**: Random voice (leave all prompt fields empty)
    
    **Example (Built-in):**
    - text: "Hello world"
    - use_builtin_prompt: "a"
    
    **Example (Custom Voice):**
    - text: "This will sound like me"
    - prompt_audio: [your_voice.wav]
    - prompt_text: "Transcript of your voice sample"
    
    **Returns:** WAV audio file
    """
    if generator is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if not text or len(text.strip()) == 0:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    
    context = []
    
    try:
        # Mode 1: Use built-in prompt
        if use_builtin_prompt:
            builtin_prompts = {
                "a": "./local_models/csm-1b/prompts/conversational_a.wav",
                "b": "./local_models/csm-1b/prompts/conversational_b.wav",
            }
            builtin_texts = {
                "a": "like revising for an exam I'd have to try and like keep up the momentum",
                "b": "like a super Mario level. Like it's very like high detail.",
            }
            
            if use_builtin_prompt not in builtin_prompts:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Invalid prompt '{use_builtin_prompt}'. Use 'a' or 'b'"
                )
            
            prompt_path = builtin_prompts[use_builtin_prompt]
            
            if not os.path.exists(prompt_path):
                raise HTTPException(
                    status_code=404,
                    detail=f"Built-in prompt not found at {prompt_path}. Run download_models.py"
                )
            
            # Load built-in prompt
            audio_tensor, sample_rate = torchaudio.load(prompt_path)
            audio_tensor = audio_tensor.squeeze(0)
            audio_tensor = torchaudio.functional.resample(
                audio_tensor,
                orig_freq=sample_rate,
                new_freq=generator.sample_rate
            )
            
            context.append(Segment(
                speaker=speaker,
                text=builtin_texts[use_builtin_prompt],
                audio=audio_tensor
            ))
            
            print(f"Using built-in prompt '{use_builtin_prompt}'")
        
        # Mode 2: Use uploaded custom voice
        elif prompt_audio and prompt_text:
            if not prompt_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="prompt_text is required when using custom prompt_audio"
                )
            
            # Save uploaded file temporarily
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
                content = await prompt_audio.read()
                tmp.write(content)
                tmp_path = tmp.name
            
            try:
                # Load audio
                audio_tensor, sample_rate = torchaudio.load(tmp_path)
                audio_tensor = audio_tensor.squeeze(0)
                
                # Resample if needed
                if sample_rate != generator.sample_rate:
                    audio_tensor = torchaudio.functional.resample(
                        audio_tensor,
                        orig_freq=sample_rate,
                        new_freq=generator.sample_rate
                    )
                
                context.append(Segment(
                    speaker=speaker,
                    text=prompt_text,
                    audio=audio_tensor
                ))
                
                print(f"Using custom voice prompt (transcript: '{prompt_text[:30]}...')")
                
            finally:
                # Clean up temp file
                os.unlink(tmp_path)
        
        # Mode 3: No prompt (random voice)
        else:
            print("No prompt provided - using random voice")
        
        # Generate audio
        print(f"Generating: '{text[:50]}...' (speaker={speaker})")
        
        audio = generator.generate(
            text=text,
            speaker=speaker,
            context=context,
            max_audio_length_ms=max_audio_length_ms,
            temperature=temperature,
            topk=topk,
        )
        
        # Save to file
        filename = f"tts_prompt_{uuid.uuid4().hex}.wav"
        filepath = OUTPUT_DIR / filename
        
        torchaudio.save(
            str(filepath),
            audio.unsqueeze(0).cpu(),
            generator.sample_rate
        )
        
        print(f"✓ Generated: {filename}")
        
        return FileResponse(
            path=filepath,
            media_type="audio/wav",
            filename=filename
        )
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"✗ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/generate-stream")
async def generate_stream(request: TTSRequest):
    """
    Generate speech and return as audio stream (no file saved)
    
    **Example Request:**
    ```json
    {
        "text": "Stream this audio",
        "speaker": 0
    }
    ```
    
    **Returns:** Streaming WAV audio
    """
    if generator is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if not request.text or len(request.text.strip()) == 0:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    
    try:
        print(f"Streaming: '{request.text[:50]}...'")
        
        # Generate audio
        audio = generator.generate(
            text=request.text,
            speaker=request.speaker,
            context=[],
            max_audio_length_ms=request.max_audio_length_ms,
            temperature=request.temperature,
            topk=request.topk,
        )
        
        # Convert to bytes
        buffer = io.BytesIO()
        torchaudio.save(
            buffer,
            audio.unsqueeze(0).cpu(),
            generator.sample_rate,
            format="wav"
        )
        buffer.seek(0)
        
        print(f"✓ Streaming complete")
        
        return StreamingResponse(
            buffer,
            media_type="audio/wav",
            headers={
                "Content-Disposition": "inline; filename=speech.wav"
            }
        )
        
    except Exception as e:
        print(f"✗ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/voices")
async def list_voices():
    """
    List available built-in voice prompts
    
    **Returns:** Dictionary of available voice prompts
    """
    prompts = {
        "a": {
            "id": "a",
            "name": "Conversational A",
            "description": "Casual, conversational voice",
            "file": "conversational_a.wav",
            "available": os.path.exists("./local_models/csm-1b/prompts/conversational_a.wav")
        },
        "b": {
            "id": "b",
            "name": "Conversational B",
            "description": "Animated, expressive voice",
            "file": "conversational_b.wav",
            "available": os.path.exists("./local_models/csm-1b/prompts/conversational_b.wav")
        }
    }
    
    return {
        "builtin_prompts": prompts,
        "custom_upload": {
            "supported": True,
            "formats": ["wav", "mp3", "flac"],
            "note": "Upload your own voice sample with transcript for voice cloning"
        }
    }

@app.get("/outputs")
async def list_outputs():
    """
    List all generated audio files
    
    **Returns:** List of generated files with metadata
    """
    try:
        files = []
        for filepath in OUTPUT_DIR.glob("*.wav"):
            stat = filepath.stat()
            files.append({
                "filename": filepath.name,
                "size_bytes": stat.st_size,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "created": stat.st_ctime,
                "url": f"/outputs/{filepath.name}"
            })
        
        # Sort by creation time (newest first)
        files.sort(key=lambda x: x["created"], reverse=True)
        
        return {
            "total_files": len(files),
            "files": files
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/outputs/{filename}")
async def get_output_file(filename: str):
    """
    Download a specific generated audio file
    
    **Parameters:**
    - filename: The filename to download
    
    **Returns:** WAV audio file
    """
    filepath = OUTPUT_DIR / filename
    
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=filepath,
        media_type="audio/wav",
        filename=filename
    )

@app.delete("/outputs/{filename}")
async def delete_output(filename: str):
    """
    Delete a generated audio file
    
    **Parameters:**
    - filename: The filename to delete
    
    **Returns:** Success message
    """
    filepath = OUTPUT_DIR / filename
    
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    try:
        filepath.unlink()
        print(f"✓ Deleted: {filename}")
        return {"message": f"File {filename} deleted successfully"}
    except Exception as e:
        print(f"✗ Error deleting {filename}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/outputs")
async def delete_all_outputs():
    """
    Delete all generated audio files
    
    **Returns:** Number of files deleted
    """
    try:
        count = 0
        for filepath in OUTPUT_DIR.glob("*.wav"):
            filepath.unlink()
            count += 1
        
        print(f"✓ Deleted {count} files")
        return {
            "message": f"Deleted {count} files",
            "count": count
        }
    except Exception as e:
        print(f"✗ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "=" * 60)
    print("Starting CSM Speech Generation API Server")
    print("=" * 60)
    print("\nMake sure you have:")
    print("  1. Downloaded models: python download_models.py")
    print("  2. Llama tokenizer available (LM Studio or local)")
    print("\nServer will start at: http://localhost:8000")
    print("API Documentation: http://localhost:8000/docs")
    print("=" * 60 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)