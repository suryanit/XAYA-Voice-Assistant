# Building Xaya: A Low-Latency Voice Assistant with Amazon Nova

Customer support in e-commerce is often a source of friction. Navigating complex menus or waiting for live chat agents can be frustrating for customers who simply want to check an order status or update a shipping address.

Xaya is a voice-first AI assistant designed for the AYA Store that addresses these pain points. By combining real-time audio with intelligent reasoning, it provides a fast and secure way for customers to manage their orders using natural speech.

## Architecture: Fast and Secure
To build Xaya, we used a dual-model approach on Amazon Bedrock. This strategy balances the need for sub-second response times with the requirement for robust data security.

### 1. Amazon Nova 2 Sonic: The Voice Engine
For real-time interaction, we used Nova 2 Sonic. Its bidirectional streaming capability allows us to process user audio and generate agent speech simultaneously via WebSockets.
- **Latency**: Sonic is optimized for speed, ensuring that the assistant feels responsive and natural.
- **Intent Recognition**: Xaya is designed to be proactive. If a user makes an incomplete request—like "Cancel my order" without providing an ID—the agent recognizes the missing parameter and asks for it immediately.

### 2. Amazon Nova 2 Lite: The Reasoning Guardrail
Security is critical for operations that modify data. For actions like order cancellations or address updates, we integrated Nova 2 Lite as a reasoning layer.
- **Context Verification**: Before a "write" operation is executed, Nova Lite analyzes the entire conversation history to verify explicit user intent.
- **State Awareness**: Xaya validates the current state of an order from Amazon DynamoDB (e.g., ensuring it hasn't already been shipped) before requesting final confirmation.

## Tech Stack
*   **Amazon Bedrock** (Nova Sonic & Nova Lite)
*   **LangChain** (Tool definition and schema management)
*   **Amazon DynamoDB**
*   **FastAPI** (Python)
*   **React** (Vite + Tailwind CSS)

## A Data-Rich Dashboard
Complementing the voice interface is a React-based dashboard that displays:
- **Live Order Tracking**: A real-time view of order history synced with DynamoDB.
- **Visual Reasoning**: A log that shows the AI's internal decision-making process, providing transparency for every action taken or blocked.
- **Persistent Sessions**: Conversation history is maintained across browser refreshes and multiple tabs, ensuring context is never lost.

## Conclusion
Xaya demonstrates that conversational commerce is ready for real-world use when powered by the right foundation models. By using Nova Sonic for speed and Nova Lite for reasoning, we've created a support interface that is more efficient than a GUI and more secure than a standard chatbot.

The era of navigating support menus is over. With Xaya, all you have to do is ask.
