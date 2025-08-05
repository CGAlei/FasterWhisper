#!/usr/bin/env python3
"""
llm_refiner.py
LLM-based transcription refinement using OpenRouter API.
Provides post-processing capabilities to improve transcription quality.
"""

import os
import asyncio
import httpx
import yaml
from typing import Optional, Dict, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class TranscriptionRefiner:
    """Handles LLM-based refinement of transcribed text using OpenRouter API."""
    
    def __init__(self, prompts_file: str = "prompts.yml"):
        """Initialize the refiner with configuration."""
        try:
            self.api_key = os.getenv("OPENROUTER_API_KEY")
            self.model = os.getenv("LLM_MODEL", "openai/gpt-4.1-preview")
            self.base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
            
            # Validate timeout setting
            try:
                self.timeout = int(os.getenv("OPENROUTER_TIMEOUT", "30"))
                if self.timeout <= 0 or self.timeout > 300:
                    self.timeout = 30
            except ValueError:
                self.timeout = 30
                
            self.enabled = os.getenv("LLM_ENABLED", "true").lower() in ["true", "1", "yes", "on"]
        except Exception as e:
            self.enabled = False
            self.config_error = f"Error reading environment configuration: {str(e)}"
            return
        
        # Load prompts from YAML file
        self.prompts = self._load_prompts(prompts_file)
        
        # Validate configuration
        if not self.api_key or self.api_key == "your_openrouter_api_key_here":
            self.enabled = False
            self.config_error = "OpenRouter API key not configured. Please set OPENROUTER_API_KEY in .env file"
        else:
            self.config_error = None
    
    def _load_prompts(self, prompts_file: str) -> Dict[str, Any]:
        """Load prompts from YAML configuration file."""
        try:
            with open(prompts_file, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            # Fallback prompts if file not found
            return {
                "refine_transcription": {
                    "system": "You are a transcription refinement expert. Correct grammar, punctuation, and improve readability while preserving original meaning.",
                    "user_template": "Please refine this transcription:\n\n{text}"
                }
            }
        except Exception as e:
            raise ValueError(f"Error loading prompts file: {e}")
    
    async def refine_text(self, text: str, language: str = "en") -> tuple[Optional[str], Optional[str]]:
        """
        Refine transcribed text using LLM.
        
        Args:
            text: The transcribed text to refine
            language: Language code (en, es, etc.) for language-specific prompts
            
        Returns:
            Tuple of (refined_text, error_message). If successful: (text, None), if failed: (None, error)
        """
        if not self.enabled:
            return None, self.config_error or "LLM refinement is disabled"
            
        if not text.strip():
            return None, "No text provided for refinement"
        
        try:
            # Convert traditional Chinese to simplified Chinese if needed
            if language == "zh":
                from utils import convert_traditional_to_simplified
                text = convert_traditional_to_simplified(text)
            
            # Select appropriate prompt based on language
            prompt_key = f"refine_{language}" if f"refine_{language}" in self.prompts else "refine_transcription"
            prompt_config = self.prompts[prompt_key]
            
            # Prepare the API request
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/FasterWhisper-Transcription",
                "X-Title": "FasterWhisper Transcription Refiner"
            }
            
            # Format the user prompt with the text
            user_content = prompt_config["user_template"].format(text=text)
            
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": prompt_config["system"]
                    },
                    {
                        "role": "user", 
                        "content": user_content
                    }
                ],
                "temperature": 0.1,  # Low temperature for consistent refinement
                "max_tokens": min(len(text) * 2, 4000),  # Allow expansion but limit tokens
                "top_p": 0.9
            }
            
            # Make the API request
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                
                # Handle API errors
                if response.status_code == 401:
                    return None, "Invalid OpenRouter API key. Please check your .env file"
                elif response.status_code == 429:
                    return None, "API rate limit exceeded. Please try again later"
                elif response.status_code == 500:
                    return None, "OpenRouter API server error. Please try again later"
                elif response.status_code != 200:
                    return None, f"OpenRouter API error {response.status_code}: {response.text[:100]}"
                
                # Parse response
                try:
                    result = response.json()
                except Exception:
                    return None, "Invalid JSON response from OpenRouter API"
                
                if "choices" not in result or not result["choices"]:
                    return None, "No response choices returned from OpenRouter API"
                
                if "message" not in result["choices"][0] or "content" not in result["choices"][0]["message"]:
                    return None, "Invalid response format from OpenRouter API"
                
                refined_text = result["choices"][0]["message"]["content"].strip()
                
                # Validate the refined text
                if len(refined_text) == 0:
                    return None, "Empty response from LLM"
                elif refined_text == text:
                    return None, "No improvements suggested by LLM"
                else:
                    return refined_text, None
                    
        except httpx.TimeoutException:
            return None, f"Request timed out after {self.timeout} seconds. Check your internet connection"
        except httpx.ConnectError:
            return None, "Cannot connect to OpenRouter API. Check your internet connection"
        except httpx.RequestError as e:
            return None, f"Network error: {str(e)}"
        except Exception as e:
            return None, f"Unexpected error during refinement: {str(e)}"
    
    def is_enabled(self) -> bool:
        """Check if LLM refinement is enabled and properly configured."""
        return self.enabled and self.api_key and self.api_key != "your_openrouter_api_key_here"


# Convenience function for easy usage
async def refine_transcription(text: str, language: str = "en") -> tuple[Optional[str], Optional[str]]:
    """
    Convenience function to refine transcription text.
    
    Args:
        text: The transcribed text to refine
        language: Language code for language-specific prompts
        
    Returns:
        Tuple of (refined_text, error_message). If successful: (text, None), if failed: (None, error)
    """
    try:
        refiner = TranscriptionRefiner()
        return await refiner.refine_text(text, language)
    except Exception as e:
        return None, f"Failed to initialize transcription refiner: {str(e)}"