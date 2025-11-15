from typing import Any, Dict, Iterator, List, Optional

from langchain_core.callbacks import (
    CallbackManagerForLLMRun,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from modelscope import AutoModelForCausalLM, AutoTokenizer
from pydantic import Field


model_name = "qwen/Qwen2.5-3B-Instruct-GPTQ-Int8"
model_llm = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype="auto", device_map="auto")
tokenizer_llm = AutoTokenizer.from_pretrained(model_name)

class ModelQwen25_3B(BaseChatModel):

    model_name: str = Field(alias="model")
    """The name of the model"""

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
#        last_message = messages[-1].content
        print(f"messages: {messages}")

        text = tokenizer_llm.apply_chat_template(str(messages), tokenize=False, add_generation_prompt=True)
        model_inputs = tokenizer_llm([text], return_tensors="pt").to(model_llm.device)

        generated_ids = model_llm.generate(**model_inputs, max_new_tokens=512)
        generated_ids = [
            output_ids[len(input_ids) :] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]

        generated_text = tokenizer_llm.batch_decode(generated_ids, skip_special_tokens=True)[0]
        message = AIMessage(
            content=generated_text,
            additional_kwargs={},  # Used to add additional payload to the message
#            response_metadata={  # Use for response metadata
#                "time_in_seconds": 3,
#            },
            usage_metadata={
                "input_tokens": len(model_inputs.input_ids[0]),
                "output_tokens": len(generated_ids[0]),
                "total_tokens": len(model_inputs.input_ids[0]) + len(generated_ids[0]),
            },
        )
        print(f"message: {message}")

        generation = ChatGeneration(message=message)
        return ChatResult(generations=[generation])

    @property
    def _llm_type(self) -> str:
        """Get the type of language model used by this chat model."""
        return "qwen25_3b"

    @property
    def _identifying_params(self) -> Dict[str, Any]:
        """Return a dictionary of identifying parameters.

        This information is used by the LangChain callback system, which
        is used for tracing purposes make it possible to monitor LLMs.
        """
        return {
            # The model name allows users to specify custom token counting
            # rules in LLM monitoring applications (e.g., in LangSmith users
            # can provide per token pricing for their model and monitor
            # costs for the given LLM.)
            "model_name": self.model_name,
        }
