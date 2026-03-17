# Xaya: Voice-First Support Assistant

Xaya is a voice-driven AI assistant for the AYA Store. It provides a natural, hands-free interface for customers to manage orders and access support policies without navigating traditional menus.

## Overview
Xaya uses real-time audio streaming and intent recognition to handle common e-commerce tasks. By replacing manual searches with voice commands, it significantly reduces the time required for order tracking, address updates, and support inquiries.

## Architecture and Safety
The system uses a dual-model approach on Amazon Bedrock to balance responsiveness with data integrity:

1. **Amazon Nova Sonic**: Handles bidirectional audio streaming. It processes user speech and generates agent responses with sub-second latency, enabling fluid conversation.
2. **Amazon Nova Lite**: Acts as a reasoning layer for state-changing operations. Before an order is cancelled or an address is updated, Nova Lite reviews the conversation context to verify explicit user consent.

## Key Features
- **Session Persistence**: Conversations are maintained across browser refreshes and multiple tabs for a continuous experience.
- **Proactive Parameter Gathering**: The agent automatically asks for missing information (like order IDs) before attempting to execute a tool.
- **State Validation**: Cancellations and returns are only permitted for items in valid states (e.g., PENDING for cancellation).
- **Dashboard Interface**: A side-by-side view showing the chat transcript alongside a live order tracker and the agent's internal reasoning.

## Technical Stack
- **Backend**: FastAPI (Python) orchestrating Bedrock streams and LangChain-defined tools.
- **Frontend**: React + Tailwind CSS with a custom LPCM audio pipeline.
- **Tools**: LangChain for structured tool definition and schema management.
- **Storage**: Amazon DynamoDB for orders, policies, and support tickets.

---

### Getting Started
For setup and testing instructions, please refer to the [Local Demo Guide](LOCAL_DEMO_GUIDE.md).
