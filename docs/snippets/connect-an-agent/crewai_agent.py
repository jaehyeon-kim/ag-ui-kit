"""A CrewAI flow that ag-ui-kit can open."""

# --8<-- [start:agent]
from ag_ui_crewai import (
    CopilotKitState,
    add_crewai_flow_fastapi_endpoint,
    copilotkit_stream,
)
from crewai.flow.flow import Flow, start
from fastapi import FastAPI
from litellm import acompletion


class ShopFlow(Flow[CopilotKitState]):
    """Answers the last message."""

    @start()
    async def chat(self) -> None:
        """Ask the model, and stream its answer."""
        response = await copilotkit_stream(
            await acompletion(
                model="openai/gpt-5", messages=self.state.messages, stream=True
            )
        )
        self.state.messages.append(response.choices[0].message)


app = FastAPI()
add_crewai_flow_fastapi_endpoint(app, ShopFlow(), "/", emit_interrupt_outcome=True)
# --8<-- [end:agent]

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
