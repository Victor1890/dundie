from typing import Optional

import requests

class LMStudioConversation:
    """
    Use LM Studio for conversational text generation
    """
    
    def __init__(self, api_url: str = "http://localhost:1234", model: str = None):
        self.api_url = api_url.rstrip('/')
        self.session = requests.Session()
        self.model = model
        self.conversation_history = []
        
        # Verify connection
        try:
            response = self.session.get(f"{self.api_url}/v1/models", timeout=5)
            if response.status_code == 200:
                models_data = response.json()
                if models_data.get('data'):
                    available_model = models_data['data'][0]['id']
                    self.model = model or available_model
                    print(f"✓ Connected to LM Studio for conversation")
                    print(f"  Using model: {self.model}")
                else:
                    raise Exception("No models loaded in LM Studio")
            else:
                raise Exception(f"Status {response.status_code}")
        except Exception as e:
            raise ConnectionError(f"Cannot connect to LM Studio at {self.api_url}: {e}")
    
    def chat(self, user_message: str, system_prompt: Optional[str] = None) -> str:
        """
        Generate conversational response using LM Studio
        
        Args:
            user_message: User's input message
            system_prompt: Optional system prompt to guide the conversation
            
        Returns:
            Generated response text
        """
        try:
            # Build messages for chat completion
            messages = []
            
            if system_prompt:
                messages.append({
                    "role": "system",
                    "content": system_prompt
                })
            
            # Add conversation history
            messages.extend(self.conversation_history)
            
            # Add current user message
            messages.append({
                "role": "user",
                "content": user_message
            })
            
            # Call LM Studio chat completion API
            response = self.session.post(
                f"{self.api_url}/v1/chat/completions",
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 150,
                },
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                
                if 'choices' in data and len(data['choices']) > 0:
                    assistant_message = data['choices'][0]['message']['content']
                    
                    # Add to conversation history
                    self.conversation_history.append({
                        "role": "user",
                        "content": user_message
                    })
                    self.conversation_history.append({
                        "role": "assistant",
                        "content": assistant_message
                    })
                    
                    # Keep only last 10 messages to avoid context overflow
                    if len(self.conversation_history) > 10:
                        self.conversation_history = self.conversation_history[-10:]
                    
                    return assistant_message
                else:
                    raise Exception("No response from model")
            else:
                raise Exception(f"API returned {response.status_code}: {response.text}")
                
        except Exception as e:
            print(f"✗ LM Studio conversation failed: {e}")
            return "I'm having trouble generating a response right now."
    
    def reset_conversation(self):
        """Clear conversation history"""
        self.conversation_history = []

