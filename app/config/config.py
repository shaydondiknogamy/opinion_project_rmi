from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
import socket
from pathlib import Path

if socket.gethostname().lower() == "saitraininga":
    env_file = Path(__file__).parent / "dev.env"
else:
    env_file = Path(__file__).parent / "prod.env"


class Settings(BaseSettings):
    """Consolidated configuration for the application."""

    APP_NAME: str = Field(description="The name of the application.")
    APP_VERSION: str = Field(description="The version of the application.")
    APP_HOST: str = Field(description="The host address to bind the application to.")
    APP_PORT: int = Field(description="The port to bind the application to.")
    APP_ENV: str = socket.gethostname()
    APP_DEBUG: bool = Field(description="Whether to enable debug mode.")
    APP_SEMAPHORE: int = Field(description="Maximum number of concurrent requests to process.")
    APP_ROOT_DIR: Path = Field(default=Path(__file__).parent.parent.parent, description="The root directory of the application.")
    DB_DIR: str = Field(description="The directory where the local database is stored.")
    DB_NAME: str = Field(description="The name of the local database file.")
    APP_DOC_LIMIT: int = Field(default=0,description="Limit on the number of documents to process.")
    LLM_MODEL: str = Field(description="The LLM model identifier to use.")
    LLM_BASE_URL: str = Field(description="The base URL for the LLM API.")
    LLM_API_KEY: str = Field(description="The API key for LLM authentication.")
    LLM_TEMPERATURE: float = Field(description="The temperature for LLM sampling.")
    LLM_THINKING: bool = Field(description="Whether to enable thinking mode for the LLM.")
    LLM_SYSTEM_PROMPT: Path = Field(default=Path(__file__).parent / "system_prompt_prep.md", description="Path to the system prompt markdown file for preparation.")
    LLM_EXTRACTION_SYSTEM_PROMPT: Path = Field(default=Path(__file__).parent / "system_prompt.md", description="Path to the system prompt markdown file for extraction.")
    TARGET_RESOLUTION: int = Field(default=1080, description="Minimum dimension for high-resolution image extraction.")
    API_TIMEOUT: int = Field(description="Timeout for external API requests.")
    GET_FILE_URL: str = Field(description="URL template for fetching files from the Data API.")
    GET_MICHRAZ_URL: str = Field(description="URL template for fetching michraz details from the Data API.")
    ARIZE_ENDPOINT: str = Field(description="The Arize endpoint URL for tracing.")
    ARIZE_BASE_URL: str = Field(description="The base URL for Arize Phoenix.")
    API_KEY: str = Field(description="The API key for TZRUFA.")
    RESULTS_URL: str = Field(description="The URL for updating document extraction data.")


    
    
    model_config = SettingsConfigDict(env_file=env_file, env_prefix="TZRUFA_", extra="ignore")


settings = Settings()

