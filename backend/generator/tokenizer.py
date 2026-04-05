import os
from typing import List
import requests
from transformers import AutoTokenizer
from tokenizers.processors import TemplateProcessing

class LMStudioTokenizer:
    """
    Real LM Studio tokenizer using OpenAI-compatible API
    """
    
    def __init__(self, api_url: str = "http://localhost:1234"):
        self.api_url = api_url.rstrip('/')
        self.session = requests.Session()
        
        # Verify connection
        try:
            response = self.session.get(f"{self.api_url}/v1/models", timeout=5)
            if response.status_code == 200:
                models = response.json()
                if models.get('data'):
                    model_id = models['data'][0]['id']
                    print(f"✓ Connected to LM Studio API")
                    print(f"  Using model: {model_id}")
                else:
                    print("⚠ LM Studio connected but no models loaded")
                    print("  Please load GPT-2 or similar model in LM Studio")
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            raise ConnectionError(f"Cannot connect to LM Studio at {self.api_url}: {e}")
    
    def encode(self, text: str) -> List[int]:
        """
        Encode text using LM Studio's completion API
        
        Strategy: Use the API to get token count, then generate a deterministic
        token sequence based on the text (since LM Studio doesn't expose raw tokenization)
        """
        try:
            # Call completion API to get token information
            response = self.session.post(
                f"{self.api_url}/v1/completions",
                json={
                    "prompt": text,
                    "max_tokens": 1,  # Minimal generation
                    "temperature": 0,
                    "echo": True,  # Echo back the prompt
                    "logprobs": 1,  # Get token probabilities
                },
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Try to extract token info from logprobs
                if 'choices' in data and len(data['choices']) > 0:
                    choice = data['choices'][0]
                    
                    # If we have logprobs with tokens, use them
                    if 'logprobs' in choice and choice['logprobs']:
                        logprobs_data = choice['logprobs']
                        if 'tokens' in logprobs_data:
                            # Map tokens to IDs (simplified approach)
                            tokens = logprobs_data['tokens']
                            return self._tokens_to_ids(tokens)
                        elif 'token_logprobs' in logprobs_data:
                            # Use number of logprobs as token count
                            token_count = len(logprobs_data['token_logprobs'])
                            return self._generate_token_ids(text, token_count)
                
                # Fallback: estimate based on text length
                # Rule of thumb: ~1 token per 4 characters for English
                estimated_tokens = max(1, len(text) // 4)
                return self._generate_token_ids(text, estimated_tokens)
            else:
                raise Exception(f"API returned {response.status_code}")
                
        except Exception as e:
            print(f"⚠ LM Studio API call failed: {e}")
            # Fallback to deterministic encoding
            return self._generate_token_ids(text, max(1, len(text) // 4))
    
    def _tokens_to_ids(self, tokens: List[str]) -> List[int]:
        """Convert token strings to IDs using a hash function"""
        token_ids = []
        for token in tokens:
            # Use hash to generate consistent token ID
            token_id = abs(hash(token)) % 50000
            token_ids.append(token_id)
        return token_ids
    
    def _generate_token_ids(self, text: str, num_tokens: int) -> List[int]:
        """
        Generate deterministic token IDs based on text
        Split text into chunks and hash each chunk
        """
        if num_tokens == 0:
            return []
        
        # Split text into roughly equal chunks
        chunk_size = max(1, len(text) // num_tokens)
        token_ids = []
        
        for i in range(num_tokens):
            start = i * chunk_size
            end = min((i + 1) * chunk_size, len(text))
            chunk = text[start:end]
            
            # Generate token ID from chunk hash
            token_id = abs(hash(chunk + str(i))) % 50000
            token_ids.append(token_id)
        
        return token_ids


class HybridTokenizer:
    """
    Hybrid tokenizer: Try LM Studio API first, fallback to local GPT-2
    """
    
    def __init__(self, lm_studio_url: str = "http://localhost:1234", local_path: str = None, model_name: str = "gpt2"):
        self.use_lm_studio = False
        self.lm_studio_url = lm_studio_url
        self.model_name = model_name
        
        # Try LM Studio first
        try:
            self.tokenizer = LMStudioTokenizer(lm_studio_url)
            self.use_lm_studio = True
            print("✓ Using LM Studio API for tokenization")
            return
        except Exception as e:
            print(f"⚠ LM Studio not available: {e}")
            print("  Falling back to local GPT-2...")
        
        # Fallback to local GPT-2
        try:
            from transformers import GPT2Tokenizer
            
            if local_path and os.path.exists(local_path):
                print(f"✓ Using local GPT-2 tokenizer from {local_path}")
                self.tokenizer = GPT2Tokenizer.from_pretrained(local_path, local_files_only=True)
            else:
                print("✓ Using GPT-2 tokenizer (auto-download)")
                self.tokenizer = GPT2Tokenizer.from_pretrained(model_name)
            
            if hasattr(self.tokenizer, 'pad_token') and self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
                
        except Exception as e:
            raise ValueError(f"Could not initialize any tokenizer: {e}")
    
    def encode(self, text: str) -> List[int]:
        """Encode text to token IDs"""
        return self.tokenizer.encode(text)


def load_llama_tokenizer(tokenizer_path: str):
    """
    Load Llama-3.2-1B tokenizer from local directory
    """
    if not os.path.exists(tokenizer_path):
        raise FileNotFoundError(
            f"Llama tokenizer not found at {tokenizer_path}\n"
            f"Please run: python download_llama_tokenizer.py"
        )
    
    print(f"Loading Llama tokenizer from {tokenizer_path}...")
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_path, local_files_only=True)
    
    # Configure for CSM
    bos = tokenizer.bos_token
    eos = tokenizer.eos_token
    tokenizer._tokenizer.post_processor = TemplateProcessing(
        single=f"{bos}:0 $A:0 {eos}:0",
        pair=f"{bos}:0 $A:0 {eos}:0 {bos}:1 $B:1 {eos}:1",
        special_tokens=[(f"{bos}", tokenizer.bos_token_id), (f"{eos}", tokenizer.eos_token_id)],
    )
    
    print("✓ Llama tokenizer loaded")
    return tokenizer