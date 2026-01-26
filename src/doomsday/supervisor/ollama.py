"""
Ollama server management for Doomsday.

Manages the Ollama LLM server lifecycle, including startup,
health checking, and model loading.
"""

import asyncio
import logging
from pathlib import Path

import httpx

from doomsday.supervisor.process import ProcessManager

logger = logging.getLogger(__name__)

# Default Ollama settings
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 11434


class OllamaManager:
    """
    Manages the Ollama LLM server.
    
    Handles:
    - Starting ollama serve with proper environment
    - Health checking via API
    - Model listing and loading
    """
    
    def __init__(
        self,
        binary: Path,
        models_dir: Path,
        process_manager: ProcessManager,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
    ) -> None:
        """
        Initialize the Ollama manager.
        
        Args:
            binary: Path to the ollama binary
            models_dir: Directory containing GGUF model files
            process_manager: ProcessManager instance for lifecycle management
            host: Host to bind to
            port: Port to listen on
        """
        self.binary = binary
        self.models_dir = models_dir
        self.process_manager = process_manager
        self.host = host
        self.port = port
        self._client: httpx.AsyncClient | None = None
    
    @property
    def base_url(self) -> str:
        """Return the base URL for the Ollama API."""
        return f"http://{self.host}:{self.port}"
    
    @property
    def api_url(self) -> str:
        """Return the full API URL."""
        return f"{self.base_url}/api"
    
    async def start(self) -> None:
        """
        Start the Ollama server.
        
        Sets up the environment variables and starts the process.
        """
        if not self.binary.exists():
            raise FileNotFoundError(f"Ollama binary not found: {self.binary}")
        
        if not self.models_dir.exists():
            logger.warning(f"Models directory does not exist: {self.models_dir}")
            self.models_dir.mkdir(parents=True, exist_ok=True)
        
        env = {
            "OLLAMA_HOST": f"{self.host}:{self.port}",
            "OLLAMA_MODELS": str(self.models_dir),
            # Disable Ollama's auto-update check
            "OLLAMA_NOPRUNE": "1",
        }
        
        cmd = [str(self.binary), "serve"]
        
        await self.process_manager.start(
            name="ollama",
            cmd=cmd,
            env=env,
            health_check=self._health_check,
        )
    
    async def stop(self) -> None:
        """Stop the Ollama server."""
        await self.process_manager.stop("ollama")
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def wait_ready(self, timeout: float = 60.0) -> bool:
        """
        Wait for the Ollama server to become ready.
        
        Args:
            timeout: Maximum seconds to wait
        
        Returns:
            True if ready, False if timeout
        """
        return await self.process_manager.wait_healthy("ollama", timeout=timeout)
    
    async def is_running(self) -> bool:
        """Check if the Ollama server is running."""
        return self.process_manager.is_running("ollama")
    
    async def _health_check(self) -> bool:
        """Check if Ollama is healthy by hitting the API."""
        try:
            client = await self._get_client()
            response = await client.get(f"{self.api_url}/tags", timeout=2.0)
            return response.status_code == 200
        except Exception:
            return False
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create the HTTP client."""
        if self._client is None:
            self._client = httpx.AsyncClient()
        return self._client
    
    async def list_models(self) -> list[dict]:
        """
        List available models.
        
        Returns:
            List of model information dictionaries
        """
        client = await self._get_client()
        response = await client.get(f"{self.api_url}/tags")
        response.raise_for_status()
        data = response.json()
        return data.get("models", [])
    
    async def list_local_models(self) -> list[Path]:
        """
        List GGUF model files in the models directory.
        
        Returns:
            List of paths to GGUF files
        """
        if not self.models_dir.exists():
            return []
        return list(self.models_dir.glob("**/*.gguf"))
    
    async def pull_model(self, model_name: str) -> bool:
        """
        Pull a model from the Ollama registry.
        
        Args:
            model_name: Name of the model to pull (e.g., "qwen:1.8b")
        
        Returns:
            True if successful
        """
        logger.info(f"Pulling model: {model_name}")
        
        client = await self._get_client()
        
        # Use streaming to handle the long download
        async with client.stream(
            "POST",
            f"{self.api_url}/pull",
            json={"name": model_name},
            timeout=None,  # No timeout for downloads
        ) as response:
            response.raise_for_status()
            
            async for line in response.aiter_lines():
                if line:
                    import json
                    try:
                        data = json.loads(line)
                        status = data.get("status", "")
                        if "progress" in status.lower() or "downloading" in status.lower():
                            # Could add progress callback here
                            pass
                        logger.debug(f"Pull status: {status}")
                    except json.JSONDecodeError:
                        pass
        
        logger.info(f"Successfully pulled model: {model_name}")
        return True
    
    async def create_model_from_gguf(
        self,
        model_name: str,
        gguf_path: Path,
        system_prompt: str | None = None,
    ) -> bool:
        """
        Create an Ollama model from a local GGUF file.
        
        Args:
            model_name: Name for the created model
            gguf_path: Path to the GGUF file
            system_prompt: Optional system prompt to embed
        
        Returns:
            True if successful
        """
        if not gguf_path.exists():
            raise FileNotFoundError(f"GGUF file not found: {gguf_path}")
        
        # Build Modelfile content
        modelfile_lines = [f"FROM {gguf_path}"]
        if system_prompt:
            # Escape the system prompt for the Modelfile format
            escaped = system_prompt.replace('"', '\\"')
            modelfile_lines.append(f'SYSTEM "{escaped}"')
        
        modelfile = "\n".join(modelfile_lines)
        
        logger.info(f"Creating model '{model_name}' from {gguf_path}")
        
        client = await self._get_client()
        
        response = await client.post(
            f"{self.api_url}/create",
            json={
                "name": model_name,
                "modelfile": modelfile,
            },
            timeout=120.0,  # Model creation can take a while
        )
        response.raise_for_status()
        
        logger.info(f"Successfully created model: {model_name}")
        return True
    
    async def generate(
        self,
        model: str,
        prompt: str,
        **kwargs,
    ) -> dict:
        """
        Generate a response from the model (non-streaming).
        
        This is a simple wrapper; the runtime API should be used for
        full agent interactions.
        
        Args:
            model: Model name to use
            prompt: The prompt to send
            **kwargs: Additional parameters for the API
        
        Returns:
            Response dictionary from the API
        """
        client = await self._get_client()
        
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            **kwargs,
        }
        
        response = await client.post(
            f"{self.api_url}/generate",
            json=payload,
            timeout=300.0,
        )
        response.raise_for_status()
        return response.json()
    
    async def generate_stream(
        self,
        model: str,
        prompt: str,
        **kwargs,
    ):
        """
        Generate a response from the model with streaming.
        
        Yields:
            Parsed JSON response chunks from the API
        """
        import json as json_module
        
        client = await self._get_client()
        
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            **kwargs,
        }
        
        async with client.stream(
            "POST",
            f"{self.api_url}/generate",
            json=payload,
            timeout=None,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line:
                    yield json_module.loads(line)
