from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TICKETCREW_", env_file=".env", extra="ignore")

    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4.1-mini"
    jira_base_url: str = ""
    jira_email: str = ""
    jira_token: str = ""
    artifacts_root: str = ".ticketcrew"
    create_github_pr: bool = False
