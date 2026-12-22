import json

from langchain_ollama import ChatOllama

from langchain_core.messages import (
    HumanMessage,
    SystemMessage,
    ToolMessage
)

if __package__:
    from .agent_tools import TOOLS
else:
    from agent_tools import TOOLS


class StockLabAgent:

    def __init__(self):

        self.llm = ChatOllama(
            model="qwen2.5:3b",
            temperature=0,
            num_predict=400
        )

        # Connect business tools
        self.agent = self.llm.bind_tools(TOOLS)

        self.tools = {
            tool.name: tool
            for tool in TOOLS
        }

        # Conversational memory
        self.history = []

        self.system = SystemMessage(
            content="""
You are StockLab AI, a retail business analyst.

Use the available tools for business calculations.

Rules:
- Never invent business data.
- Use tools to obtain numerical answers.
- Do not invent missing tool arguments.
- Ask for missing cost assumptions.
- Report monetary values in Indian rupees.
- Treat the dataset as simulated.
- If information is unavailable, say so.
- Keep answers concise.
- Use previous conversation context when relevant.
"""
        )

    def ask(self, question):

        messages = [
            self.system,
            *self.history,
            HumanMessage(content=question)
        ]

        executed_tools = []

        # Allow up to three tool-calling rounds
        for _ in range(3):

            response = self.agent.invoke(messages)

            messages.append(response)

            # Stop when no tool is requested
            if not response.tool_calls:

                if response.invalid_tool_calls:
                    return (
                        "Invalid tool request. Please rephrase.",
                        executed_tools
                    )

                break

            for call in response.tool_calls:

                name = call["name"]
                arguments = call["args"]

                if name not in self.tools:

                    result = {
                        "error": "Unknown tool"
                    }

                else:

                    try:

                        result = self.tools[name].invoke(
                            arguments
                        )

                    except Exception as error:

                        result = {
                            "error": str(error)
                        }

                executed_tools.append({
                    "tool": name,
                    "arguments": arguments,
                    "result": result
                })

                messages.append(
                    ToolMessage(
                        content=json.dumps(
                            result,
                            default=str
                        ),
                        tool_call_id=call["id"]
                    )
                )

        else:

            # Force a final response without more calls
            response = self.llm.invoke(messages)

        # Store completed conversation turns
        self.history.extend([
            HumanMessage(content=question),
            response
        ])

        # Retain last four conversation turns
        self.history = self.history[-8:]

        return response.content, executed_tools

    def clear_memory(self):

        self.history = []


# Interactive testing
if __name__ == "__main__":

    print("Initializing StockLab AI Agent...")

    agent = StockLabAgent()

    print("AI Agent is ready!")
    print("Type exit to stop.")
    print("Type clear to reset memory.")

    while True:

        question = input("\nYou: ").strip()

        if question.lower() == "exit":
            break

        if question.lower() == "clear":

            agent.clear_memory()

            print("Memory cleared.")

            continue

        if not question:
            continue

        try:

            print("\nAnalysing your request...")

            answer, tools = agent.ask(question)

            print("\nTOOLS EXECUTED")

            if not tools:

                print("No tool executed.")

            for item in tools:

                print("\nTool:", item["tool"])

                print("Arguments:", item["arguments"])

                print("Result:", item["result"])

            print("\nStockLab AI Agent:")

            print(answer)

        except Exception as error:

            print("\nError:", error)