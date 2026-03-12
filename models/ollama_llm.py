import requests
import json
from utils.mylogger import MyLogger
from models.llm import LLM

_model_name_map = {
    "ollama-codellama-7b": "codellama:7b-instruct",
    "ollama-codellama-13b": "codellama:13b-instruct",
    "ollama-codellama-34b": "codellama:34b-instruct",
    "ollama-llama3-8b": "llama3:8b-instruct",
    "ollama-deepseek-coder": "deepseek-coder:6.7b-instruct",
    "ollama-mistral": "mistral:7b-instruct",
    "ollama-qwen-coder-7b": "qwen2.5-coder:7b",
    "ollama-qwen3.5": "qwen3.5:latest",
}

class SimpleTokenizer:
    """Simple tokenizer approximation for Ollama models"""
    def tokenize(self, text):
        """Approximate token count: ~4 chars per token for code/text"""
        # This is a rough approximation
        # Real tokenizers vary, but 4 chars/token is reasonable for code
        estimated_tokens = len(text) / 4
        return ['tok'] * int(estimated_tokens)

class OllamaModel(LLM):
    """
    Ollama integration for running models locally without HuggingFace/transformers.
    Requires Ollama to be installed and running: https://ollama.ai
    
    Benefits:
    - No GPU memory management needed (Ollama handles it)
    - No Windows page file issues
    - Easy model switching
    - Automatic quantization
    """
    
    def __init__(self, model_name, logger: MyLogger, **kwargs):
        # Don't call super().__init__ since we don't need transformers
        self.model_name = model_name
        self.kwargs = kwargs
        self.log = lambda x: logger.log(x) if logger else print(x)
        
        # Get Ollama model name from mapping
        try:
            self.model_id = _model_name_map[model_name.lower()]
        except KeyError:
            self.log(f">>>Model not found: {model_name}")
            self.log(f"Valid Ollama keys: {list(_model_name_map.keys())}")
            exit(1)
        
        # Ollama API endpoint
        self.api_url = kwargs.get('ollama_url', "http://localhost:11434/api/chat")
        self.generate_url = "http://localhost:11434/api/generate"
        
        # Model parameters
        self.temperature = kwargs.get('temperature', 0.01)
        self.max_tokens = kwargs.get('max_new_tokens', 1024)
        
        # Create a simple tokenizer for length checking
        # Ollama doesn't expose tokenizer, so we approximate
        self.tokenizer = SimpleTokenizer()
        
        self.log(f">>>Using Ollama model: {self.model_id}")
        self.log(f">>>Ollama API: {self.api_url}")
        
        # Verify Ollama is running and model is available
        self._check_ollama_availability()
    
    def _check_ollama_availability(self):
        """Check if Ollama is running and model is pulled"""
        try:
            # Check if Ollama is running
            response = requests.get("http://localhost:11434/api/tags", timeout=5)
            if response.status_code != 200:
                self.log(">>>ERROR: Ollama is not running!")
                self.log(">>>Start Ollama with: ollama serve")
                exit(1)
            
            # Check if model is pulled
            models = response.json().get('models', [])
            model_names = [m['name'] for m in models]
            
            # Check if our model (or base model) is in the list
            base_model = self.model_id.split(':')[0]
            if not any(base_model in name for name in model_names):
                self.log(f">>>WARNING: Model {self.model_id} may not be pulled yet")
                self.log(f">>>Pull it with: ollama pull {self.model_id}")
                self.log(f">>>Available models: {model_names}")
            else:
                self.log(f">>>Model {self.model_id} is available")
                
        except requests.exceptions.ConnectionError:
            self.log(">>>ERROR: Cannot connect to Ollama!")
            self.log(">>>Make sure Ollama is installed and running:")
            self.log(">>>  1. Download from https://ollama.ai")
            self.log(">>>  2. Run: ollama serve")
            self.log(f">>>  3. Pull model: ollama pull {self.model_id}")
            exit(1)
        except Exception as e:
            self.log(f">>>WARNING: Could not verify Ollama status: {e}")
    
    def predict(self, main_prompt, batch_size=0, no_progress_bar=False):
        """
        Main prediction method following the same interface as other models.
        
        Args:
            main_prompt: List of dicts with 'role' and 'content' keys
                        [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
            batch_size: Not used for Ollama (processes one at a time)
            no_progress_bar: Not used
        """
        if batch_size > 0:
            # Batch processing for Ollama
            results = []
            for prompt in main_prompt:
                result = self._predict_single(prompt)
                results.append(result)
            return results
        else:
            return self._predict_single(main_prompt)
    
    def _predict_single(self, main_prompt):
        """Make a single prediction using Ollama chat API"""
        try:
            # Use chat API for structured prompts
            payload = {
                "model": self.model_id,
                "messages": main_prompt,
                "stream": False,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                }
            }
            
            response = requests.post(self.api_url, json=payload, timeout=300)
            
            if response.status_code != 200:
                self.log(f">>>ERROR: Ollama API returned {response.status_code}")
                self.log(f">>>Response: {response.text}")
                return f"Error: Ollama API failed with status {response.status_code}"
            
            result = response.json()
            return result['message']['content']
            
        except requests.exceptions.Timeout:
            self.log(">>>ERROR: Ollama request timed out (>300s)")
            return "Error: Request timeout"
        except Exception as e:
            self.log(f">>>ERROR in Ollama prediction: {e}")
            return f"Error: {str(e)}"