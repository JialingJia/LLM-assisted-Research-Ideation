"""Chat models, served by Amazon Bedrock.

Settings come from the project's .env:
  AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION
      The credentials.
  BEDROCK_ENV_FILE
      Or the path of another .env file to read those three from.
"""
import os

from botocore.config import Config
from dotenv import dotenv_values, load_dotenv
from langchain_aws import ChatBedrockConverse
from langchain_core.language_models import BaseChatModel

load_dotenv()

# Writes ideas, syntheses, goals, plans and revisions, and runs the paper search.
CHAT_MODEL = os.environ.get("BEDROCK_CHAT_MODEL", "us.anthropic.claude-sonnet-4-6")
# Evaluates proposals; a different model from the writer so it doesn't grade its own work.
EVAL_MODEL = os.environ.get("BEDROCK_EVAL_MODEL", "us.anthropic.claude-sonnet-5-5")

CREDENTIALS = ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION")


def credentials() -> dict:
    values = os.environ
    if not values.get("AWS_ACCESS_KEY_ID") and values.get("BEDROCK_ENV_FILE"):
        values = dotenv_values(values["BEDROCK_ENV_FILE"])
    key_id, secret, region = (values.get(name) for name in CREDENTIALS)
    if not (key_id and secret):
        raise ValueError("No AWS credentials: set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY, or BEDROCK_ENV_FILE")
    return {
        "aws_access_key_id": key_id,
        "aws_secret_access_key": secret,
        "region_name": region or "us-east-1",
    }


def make_llm(model: str = CHAT_MODEL, temperature: float = 0.5, max_tokens: int = 8192, timeout: int = 120) -> BaseChatModel:
    settings = {}
    if temperature != 1:  # 1 is the default, and newer models reject the setting altogether
        settings["temperature"] = temperature
    return ChatBedrockConverse(
        model=model,
        max_tokens=max_tokens,
        config=Config(connect_timeout=10, read_timeout=timeout, retries={"max_attempts": 2}),
        **credentials(),
        **settings,
    )
