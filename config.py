from dotenv import dotenv_values
import os


config = dotenv_values(".env")

# конфигурация для GREEN-API
API_TOKEN = os.environ.get("API_TOKEN") or config.get('API_TOKEN')
INSTANCE_ID = os.environ.get("INSTANCE_ID") or config.get('INSTANCE_ID')
GREEN_API_URL = f"https://api.green-api.com/waInstance{INSTANCE_ID}"
