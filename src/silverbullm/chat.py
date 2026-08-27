from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage


class ChatClient:
    def __init__(self, model: str):
        self._model = init_chat_model(model)

    def invoke(self, system_prompt: str, user_message: str) -> str:
        response = self._model.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_message),
        ])
        return str(response.content)