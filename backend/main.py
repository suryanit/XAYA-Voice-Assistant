"""
Main entry point for the Xaya AI Customer Service Backend.
Handles WebSocket connections, integrates with Amazon Bedrock (Nova Sonic),
and manages the reasoning guardrail (Nova Lite).
"""

import os
import json
import uuid
import asyncio
import base64
import traceback
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import boto3

# Nova 2 Sonic Bedrock SDK (Smithy/AWS Core)
from aws_sdk_bedrock_runtime.client import BedrockRuntimeClient, InvokeModelWithBidirectionalStreamOperationInput
from aws_sdk_bedrock_runtime.models import InvokeModelWithBidirectionalStreamInputChunk, BidirectionalInputPayloadPart
from aws_sdk_bedrock_runtime.config import Config
from smithy_aws_core.identity.environment import EnvironmentCredentialsResolver

# Local Utilities & Tools
from backend_utils import get_dynamodb_resource, clean_decimal, format_db_error
from tools import (
    update_shipping_address, cancel_order, create_return_request, 
    check_refund_status, track_order, get_order_details, 
    list_user_orders, get_support_policy, create_support_ticket
)

# ── Initialization ──
app = FastAPI(title="Xaya AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For demo purposes, allow all but with credentials=False to avoid 403s
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Amazon Bedrock Clients
# Sonic is accessed via the specialized BedrockRuntimeClient for bidirectional streaming.
# Lite is accessed via the standard boto3 client for reasoning tasks.
lite_client = boto3.client('bedrock-runtime', region_name=os.getenv('AWS_DEFAULT_REGION', 'us-east-1'))
dynamodb = get_dynamodb_resource()
orders_table = dynamodb.Table('Orders')

# Global session registry to manage active voice streams
active_sessions: dict = {}
# Per-user chat history that persists across reconnects (in-memory)
user_chat_histories: dict = {}

# Tool mapping for sonic integration
tool_map = {
    "update_shipping_address": update_shipping_address,
    "cancel_order": cancel_order,
    "create_return_request": create_return_request,
    "check_refund_status": check_refund_status,
    "track_order": track_order,
    "get_order_details": get_order_details,
    "list_user_orders": list_user_orders,
    "get_support_policy": get_support_policy,
    "create_support_ticket": create_support_ticket
}

# ── Tool Schemas ──
def get_tool_schemas():
    """Generates the tool schemas required for the Nova Sonic initialization."""
    return [
        {
            "toolSpec": {
                "name": name,
                "description": fn.description,
                "inputSchema": {
                    "json": json.dumps(fn.args_schema.schema()) if hasattr(fn, 'args_schema') else "{}"
                }
            }
        } for name, fn in tool_map.items()
    ]

# Manual override for schemas since we are using simplified @tool without Pydantic schemas in some cases
tool_schemas = [
    {
        "toolSpec": {
            "name": "update_shipping_address",
            "description": update_shipping_address.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "new_address": {"type": "string"}
                },
                "required": ["order_id", "new_address"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "cancel_order",
            "description": cancel_order.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "create_return_request",
            "description": create_return_request.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "reason": {"type": "string"}
                },
                "required": ["order_id", "reason"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "check_refund_status",
            "description": check_refund_status.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "track_order",
            "description": track_order.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "get_order_details",
            "description": get_order_details.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {"order_id": {"type": "string"}},
                "required": ["order_id"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "get_support_policy",
            "description": get_support_policy.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {"category": {"type": "string", "enum": ["Returns", "Shipping", "Refunds", "General"]}},
                "required": ["category"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "create_support_ticket",
            "description": create_support_ticket.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "description": {"type": "string"}
                },
                "required": ["description"]
            })}
        }
    },
    {
        "toolSpec": {
            "name": "list_user_orders",
            "description": list_user_orders.description,
            "inputSchema": {"json": json.dumps({
                "type": "object",
                "properties": {"user_id": {"type": "string"}},
                "required": []
            })}
        }
    }
]


# ── Reasoning Engine (Nova Lite) ──
async def analyze_with_nova_lite(history: list, tool_name: str, tool_inputs: dict):
    """
    Acts as a security and logic guardrail before executing state-changing tools.
    Uses Nova Lite to determine if the user has provided explicit confirmation.
    """
    is_write_tool = tool_name in ["cancel_order", "update_shipping_address", "create_return_request", "create_support_ticket"]
    
    # Read-only tools are always safe — no need to ask Nova Lite
    if not is_write_tool:
        print(f"[Guardrail] Auto-approved read-only tool `{tool_name}`")
        return {"is_safe": True, "reasoning": f"Read-only tool '{tool_name}' auto-approved."}
    
    tool_type = "STATE-CHANGING (WRITE)"

    print(f"[Guardrail] Analyzing `{tool_name}` with {len(history)} turns of history. (v2.1-debug)")
    # Format history for the prompt
    formatted_history = []
    for turn in history[-10:]:
        if isinstance(turn, dict):
            role = turn.get('role', 'unknown').upper()
            content = turn.get('content', [])
            text = content[0].get('text', '') if content else ''
            formatted_history.append(f"{role}: {text}")
        else:
            formatted_history.append(str(turn))
    
    print(f"[Guardrail] Formatted history for prompt: {formatted_history}")
    
    prompt = (
        f"You are a logic guardrail Assistant for an e-commerce platform.\n"
        f"User requested `{tool_name}` ({tool_type}) with parameters: {json.dumps(tool_inputs)}.\n\n"
        f"CONVERSATION HISTORY:\n" + "\n".join(formatted_history) + "\n\n"
        f"DECISION RULE:\n"
        f"1. For WRITE tools: Did the Assistant previously propose this ACTION and did the user say 'yes'?\n"
        f"2. For READ-ONLY tools: Is the request relevant to the user's data and appropriate?\n\n"
        f"Return JSON: {{ \"is_safe\": boolean, \"reasoning\": \"brief explanation\" }}"
    )

    try:
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(None, lambda: lite_client.converse(
            modelId="us.amazon.nova-lite-v1:0",
            messages=[{"role": "user", "content": [{"text": prompt}]}]
        ))
        
        raw_text = response.get('output', {}).get('message', {}).get('content', [{}])[0].get('text', '')
        # Simple regex-based JSON extraction
        import re
        match = re.search(r'\{.*\}', raw_text, re.DOTALL)
        return json.loads(match.group()) if match else {"is_safe": True, "reasoning": "Defaulting to safe."}
    except Exception as e:
        print(f"[Guardrail] Error: {e}")
        return {"is_safe": True, "reasoning": "Guardrail error - bypassing."}

# ── REST API ──
@app.get("/")
def health_check():
    return {"status": "active", "service": "Xaya Backend"}

@app.get("/orders")
async def fetch_orders(user_id: str = None):
    """Synchronous DynamoDB fetch wrapped in a thread to keep FastAPI responsive."""
    from boto3.dynamodb.conditions import Attr
    
    def _run():
        if user_id:
            res = orders_table.scan(FilterExpression=Attr('user_id').eq(user_id))
        else:
            res = orders_table.scan()
        return clean_decimal(res.get('Items', []))

    try:
        return await asyncio.to_thread(_run)
    except Exception as e:
        return {"error": str(e)}

# ── Sonic Bidirectional Streaming Manager ──
class SonicStreamManager:
    """
    Manages the lifecycle of an Amazon Bedrock Nova Sonic bidirectional stream.
    Handles audio ingestion, TTR (Text-to-Speech), and Tool Execution.
    """

    SYSTEM_PROMPT = (
        "You are Xaya, a concise and friendly AI customer service agent for AYA Store. "
        "Keep responses to 1-3 short sentences. Read order ID digits individually. "
        "IMPORTANT RULES: "
        "1. ALWAYS gather required information before calling any tool. Never guess parameters. "
        "Examples: ask for order ID before cancel/return/track/details, "
        "ask for new address before updating shipping, ask for reason before creating a return, "
        "ask for description before creating a support ticket. "
        "2. Before ANY destructive action (cancel, return, update address), check the order status first "
        "using get_order_details. If the order is not in a valid state for the action "
        "(e.g., not PENDING for cancellation, not DELIVERED for return), inform the user immediately "
        "instead of asking for confirmation. Only ask for confirmation when the action is actually possible."
    )

    def __init__(self, websocket: WebSocket, session_id: str, prior_history: list = None):
        self.websocket = websocket
        self.session_id = session_id
        # user_id is the session_id itself (no timestamp suffix anymore)
        self.user_id = session_id
        self.chat_history = list(prior_history) if prior_history else []
        
        # State tracking
        self.is_active = False
        self.is_thinking_sent = False
        self.is_speaking = False
        self.has_pending_response = False
        self.last_order_id = None
        self.user_transcript_parts = []  # Accumulates user speech segments within a turn
        
        # Stream resources
        self.bedrock_client = None
        self.stream_response = None
        self.receive_stream = None
        self.response_task = None
        self.audio_content_name = None
        self.prompt_name = str(uuid.uuid4())
        self.tool_name = None
        self.tool_use_id = None
        self.tool_use_content = None

    def _init_bedrock(self):
        """Standard SDK configuration for Bedrock Runtime."""
        region = os.getenv('AWS_DEFAULT_REGION', 'us-east-1')
        config = Config(
            endpoint_uri=f"https://bedrock-runtime.{region}.amazonaws.com",
            region=region,
            aws_credentials_identity_resolver=EnvironmentCredentialsResolver(),
        )
        self.bedrock_client = BedrockRuntimeClient(config=config)

    async def initialize(self):
        """Starts the duplex stream. Config sending and await_output() must run concurrently."""
        print(f"[Sonic] Initializing session {self.session_id}...")
        try:
            if not self.bedrock_client: self._init_bedrock()
            
            # 1. Obtain the stream object
            self.stream_response = await self.bedrock_client.invoke_model_with_bidirectional_stream(
                InvokeModelWithBidirectionalStreamOperationInput(model_id='amazon.nova-sonic-v1:0')
            )
            print(f"[Sonic] Stream object obtained for {self.session_id}")
            self.is_active = True
            
            # 2. Send config AND await_output() concurrently (they depend on each other)
            async def send_config():
                init_events = [
                    self._build_session_start(),
                    self._build_prompt_start(),
                    self._build_system_prompt(),
                ]
                if self.chat_history:
                    init_events.append(self._build_history_context())
                
                for event_json in init_events:
                    await self.send_event(event_json)
                    await asyncio.sleep(0.1)
                print(f"[Sonic] Config events sent for {self.session_id}")

            # await_output() blocks until the model processes the config
            results = await asyncio.gather(
                self.stream_response.await_output(),
                send_config()
            )
            
            # Store the receive stream for later use in _process_responses
            output_obj = results[0]
            self.receive_stream = output_obj[1]
            print(f"[Sonic] receive_stream established for {self.session_id}")
            
            # 3. Start the response processing loop
            self.response_task = asyncio.create_task(self._process_responses())
            
        except Exception as e:
            print(f"[Sonic] Initialization FAILED: {e}")
            import traceback; traceback.print_exc()
            self.is_active = False

    def _build_session_start(self):
        return json.dumps({
            "event": {
                "sessionStart": {
                    "inferenceConfiguration": {
                        "temperature": 0.7,
                        "maxTokens": 1024,
                        "topP": 0.9
                    }
                }
            }
        })

    def _build_prompt_start(self):
        return json.dumps({
            "event": {
                "promptStart": {
                    "promptName": self.prompt_name,
                    "textOutputConfiguration": { "mediaType": "text/plain" },
                    "audioOutputConfiguration": {
                        "mediaType": "audio/lpcm",
                        "sampleRateHertz": 24000,
                        "sampleSizeBits": 16,
                        "channelCount": 1,
                        "voiceId": "tiffany",
                        "encoding": "base64",
                        "audioType": "SPEECH"
                    },
                    "toolUseOutputConfiguration": {
                        "mediaType": "application/json"
                    },
                    "toolConfiguration": {"tools": tool_schemas}
                }
            }
        })

    def _build_system_prompt(self):
        """Returns a list of JSON strings for the system prompt events."""
        cid = str(uuid.uuid4())
        events = [
            json.dumps({"event": {"contentStart": {"promptName": self.prompt_name, "contentName": cid, "type": "TEXT", "role": "SYSTEM", "interactive": False, "textInputConfiguration": {"mediaType": "text/plain"}}}}),
            json.dumps({"event": {"textInput": {"promptName": self.prompt_name, "contentName": cid, "content": self.SYSTEM_PROMPT}}}),
            json.dumps({"event": {"contentEnd": {"promptName": self.prompt_name, "contentName": cid}}})
        ]
        return events

    def _build_history_context(self):
        """Returns a list of JSON strings for history context events."""
        cid = str(uuid.uuid4())
        formatted = []
        for turn in self.chat_history:
            if isinstance(turn, dict):
                role = turn.get('role', 'unknown').upper()
                content = turn.get('content', [])
                text = content[0].get('text', '') if content else ''
                formatted.append(f"{role}: {text}")
            else:
                formatted.append(str(turn))
        
        text = "Context: " + "\n".join(formatted)
        events = [
            json.dumps({"event": {"contentStart": {"promptName": self.prompt_name, "contentName": cid, "type": "TEXT", "role": "SYSTEM", "interactive": False, "textInputConfiguration": {"mediaType": "text/plain"}}}}),
            json.dumps({"event": {"textInput": {"promptName": self.prompt_name, "contentName": cid, "content": text}}}),
            json.dumps({"event": {"contentEnd": {"promptName": self.prompt_name, "contentName": cid}}})
        ]
        return events

    async def send_event(self, data):
        """Send event(s) to the stream. Accepts a string or a list of strings."""
        if not self.is_active or not self.stream_response:
            return
        
        items = data if isinstance(data, list) else [data]
        for json_str in items:
            chunk = InvokeModelWithBidirectionalStreamInputChunk(value=BidirectionalInputPayloadPart(bytes_=json_str.encode('utf-8')))
            try:
                await self.stream_response.input_stream.send(chunk)
            except Exception as e:
                print(f"[Sonic] send_event error: {e}")

    async def start_audio_stream(self):
        # If the stream died (timeout), re-initialize
        if not self.is_active:
            print(f"[Sonic] Stream was inactive, re-initializing for {self.session_id}")
            await self.initialize()
        
        self.is_thinking_sent = self.has_pending_response = self.is_speaking = False
        self.user_transcript_parts = []  # Reset user transcript for new recording
        self.audio_content_name = str(uuid.uuid4())
        await self.send_event(json.dumps({
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name,
                    "contentName": self.audio_content_name,
                    "type": "AUDIO",
                    "role": "USER",
                    "interactive": True,
                    "audioInputConfiguration": {
                        "mediaType": "audio/lpcm",
                        "sampleRateHertz": 16000,
                        "sampleSizeBits": 16,
                        "channelCount": 1,
                        "encoding": "base64"
                    }
                }
            }
        }))

    async def send_audio_chunk(self, b64: str):
        if self.audio_content_name:
            await self.send_event(json.dumps({"event": {"audioInput": {"promptName": self.prompt_name, "contentName": self.audio_content_name, "content": b64}}}))

    async def end_audio_stream(self):
        """End the audio content block. NO promptEnd — Nova Sonic uses VAD (Voice Activity Detection)."""
        if self.audio_content_name:
            await self.send_event(json.dumps({"event": {"contentEnd": {"promptName": self.prompt_name, "contentName": self.audio_content_name}}}))
            print(f"[Sonic] Audio content ended")

    async def _process_responses(self):
        """Response processing loop — uses the receive_stream established during init."""
        print(f"[Processor] Starting loop for {self.session_id}")
        try:
            while self.is_active:
                try:
                    result = await self.receive_stream.receive()
                    
                    if not result.value or not result.value.bytes_:
                        continue
                    
                    response_data = result.value.bytes_.decode('utf-8')
                    json_data = json.loads(response_data)
                    
                    if 'event' not in json_data:
                        continue
                    
                    data = json_data['event']
                    
                    # ── Text Output (Response/Transcript) ──
                    if 'textOutput' in data:
                        txt = data['textOutput']['content']
                        role = data['textOutput'].get('role', '')
                        content_name = data['textOutput'].get('contentName', 'default')
                        
                        # Filter out Nova Sonic internal signals (not user-facing)
                        if '"interrupted"' in txt or 'interrupted' in txt.lower().replace(' ', ''):
                            print(f"[Processor] Barge-in detected, skipping UI text")
                            # Stop any playing audio on the frontend
                            try: await self.websocket.send_json({"type": "state", "data": "idle"})
                            except: pass
                            continue
                        
                        print(f"[Processor] textOutput: {txt[:60]}... ({role}) contentName={content_name}")
                        if role == 'ASSISTANT':
                            self.user_transcript_parts = []  # Reset user buffer when assistant speaks
                            self.has_pending_response = True
                            self.chat_history.append({"role": "assistant", "content": [{"text": txt}]})
                            await self.websocket.send_json({"type": "text", "data": txt, "contentName": content_name})
                        elif role == 'USER':
                            # Accumulate user speech segments
                            self.user_transcript_parts.append(txt)
                            accumulated = ' '.join(self.user_transcript_parts)
                            self.chat_history.append({"role": "user", "content": [{"text": txt}]})
                            await self.websocket.send_json({"type": "transcript", "role": "user", "data": accumulated, "contentName": content_name})

                    # ── Audio Block ──
                    elif 'audioOutput' in data:
                        await self.websocket.send_json({"type": "audio", "data": data['audioOutput']['content']})

                    # ── Tool Block ──
                    elif 'toolUse' in data:
                        print(f"[Processor] Tool Use: {data['toolUse']['toolName']}")
                        self.tool_name = data['toolUse']['toolName']
                        self.tool_use_id = data['toolUse']['toolUseId']
                        self.tool_use_content = data['toolUse'].get('content', '{}')

                    elif 'contentEnd' in data and data.get('contentEnd', {}).get('type') == 'TOOL':
                        print(f"[Processor] Tool contentEnd — executing tool")
                        asyncio.create_task(self._execute_tool(self.tool_use_id, self.tool_name, self.tool_use_content))

                    # ── State Management ──
                    elif 'contentStart' in data:
                        role = data['contentStart'].get('role', '')
                        if role == 'ASSISTANT' and not self.is_speaking:
                            self.is_speaking = True
                            await self.websocket.send_json({"type": "state", "data": "speaking"})

                    elif 'completionEnd' in data:
                        print(f"[Processor] Completion End")
                        self.is_speaking = False
                        if self.has_pending_response:
                            self.has_pending_response = False
                            await self.websocket.send_json({"type": "state", "data": "idle"})

                except StopAsyncIteration:
                    break
                except Exception as inner_e:
                    error_str = str(inner_e)
                    if "ValidationException" in error_str:
                        print(f"[Processor] Validation error: {error_str}")
                    else:
                        print(f"[Processor] Error receiving response: {inner_e}")
                    break

        except Exception as e:
            if self.is_active:
                print(f"[Processor] Critical Error: {e}")
                import traceback; traceback.print_exc()
        finally:
            self.is_active = False
            print(f"[Processor] Loop finished for {self.session_id}")
            try: await self.websocket.send_json({"type": "state", "data": "idle"})
            except: pass

    async def _execute_tool(self, tid, tname, tcontent):
        """Nova Lite Guardrail + Functional Tool Execution."""
        if not self.is_active: return
        
        inputs = json.loads(tcontent) if tcontent else {}
        if "order_id" in inputs: self.last_order_id = inputs["order_id"]
        
        # UI Thinking state
        if not self.is_thinking_sent:
            try: await self.websocket.send_json({"type": "state", "data": "thinking"})
            except: pass
            self.is_thinking_sent = True
        
        # Contextual Logic: Always inject our session's user_id for user-specific tools
        if tname in ["list_user_orders", "create_support_ticket"]:
            inputs["user_id"] = self.user_id  # Always override with session user_id
            if tname == "create_support_ticket" and "order_id" not in inputs: inputs["order_id"] = self.last_order_id
        
        print(f"[Tool] Executing {tname} with inputs: {inputs} (session user_id: {self.user_id})")

        try: await self.websocket.send_json({"type": "action", "data": f"🧠 Reasoning on `{tname}`..."})
        except: pass

        # Nova Lite Guardrail
        check = await analyze_with_nova_lite(self.chat_history, tname, inputs)
        reasoning = check.get('reasoning', 'No reasoning provided.')
        
        # Always send reasoning to UI
        try: await self.websocket.send_json({"type": "reasoning", "data": reasoning})
        except: pass

        if not check.get('is_safe', True):
            await self._on_tool_blocked(tid, reasoning)
            return

        # Execute
        try: await self.websocket.send_json({"type": "action", "data": f"✅ Executing `{tname}`"})
        except: pass
        fn = tool_map.get(tname)
        result = await asyncio.to_thread(fn.invoke, inputs) if fn else "Error: Tool not found."
        
        # Send back to Sonic
        await self._send_tool_result(tid, result)

    async def _on_tool_blocked(self, tid, reason):
        if not self.is_active: return
        try:
            await self.websocket.send_json({"type": "action", "data": f"❌ BLOCKED: {reason}"})
            await self._send_tool_result(tid, {"error": "Action blocked: User must confirm first."})
        except: pass

    async def _send_tool_result(self, tid, result):
        cid = str(uuid.uuid4())
        print(f"[Sonic] Sending tool result for {tid}")
        print(f"[Sonic] Result type: {type(result).__name__}, preview: {str(result)[:200]}")
        
        # 1. Content Start (TOOL role)
        await self.send_event(json.dumps({
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name,
                    "contentName": cid,
                    "role": "TOOL",
                    "type": "TOOL",
                    "interactive": False,
                    "toolResultInputConfiguration": {
                        "toolUseId": tid,
                        "type": "TEXT",
                        "textInputConfiguration": {
                            "mediaType": "text/plain"
                        }
                    }
                }
            }
        }))
        await asyncio.sleep(0.05)
        
        # 2. Tool Result Content
        # CRITICAL: content must be a stringified JSON OBJECT.
        # The model rejects bare arrays ([]) and plain text.
        # Always wrap in {"result": ...} to guarantee a valid object.
        if isinstance(result, dict):
            wrapped = clean_decimal(result)
        elif isinstance(result, list):
            wrapped = {"result": clean_decimal(result)}
        elif isinstance(result, str):
            # Try to parse if it's already JSON
            try:
                parsed = json.loads(result)
                if isinstance(parsed, dict):
                    wrapped = clean_decimal(parsed)
                else:
                    wrapped = {"result": clean_decimal(parsed) if isinstance(parsed, (dict, list)) else parsed}
            except (json.JSONDecodeError, ValueError):
                wrapped = {"result": result}
        else:
            wrapped = {"result": str(result)}
        
        content_str = json.dumps(wrapped)
        
        print(f"[Sonic] Sending toolResult content: {content_str[:200]}")
        
        await self.send_event(json.dumps({
            "event": {
                "toolResult": {
                    "promptName": self.prompt_name,
                    "contentName": cid,
                    "content": content_str
                }
            }
        }))
        await asyncio.sleep(0.05)
        
        # 3. Content End
        await self.send_event(json.dumps({
            "event": {
                "contentEnd": {
                    "promptName": self.prompt_name,
                    "contentName": cid
                }
            }
        }))
        print(f"[Sonic] Tool result sent for {tid}")

# ── WebSocket Handler ──
@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    
    # Session Management: Kill old session completely before creating new one
    if session_id in active_sessions:
        old = active_sessions[session_id]
        old.is_active = False
        # Save chat history before killing
        if old.chat_history:
            user_chat_histories[session_id] = list(old.chat_history)
        if old.response_task:
            old.response_task.cancel()
        try: await old.websocket.close()
        except: pass
        print(f"[WS] Old session {session_id} killed for replacement.")
    
    # Load existing chat history for this user
    prior = user_chat_histories.get(session_id, None)
    sonic = SonicStreamManager(websocket, session_id, prior_history=prior)
    active_sessions[session_id] = sonic
    print(f"[WS] Session {session_id} created with {len(sonic.chat_history)} history turns.")
    await sonic.initialize()
    
    try:
        while True:
            try:
                msg = await websocket.receive()
                if msg["type"] == "websocket.disconnect":
                    print(f"[WS] Disconnect message received: {session_id}")
                    break
                    
                if "bytes" in msg:
                    await sonic.send_audio_chunk(base64.b64encode(msg["bytes"]).decode('utf-8'))
                elif "text" in msg:
                    data = msg["text"]
                    print(f"[WS] Text message: {data}")
                    if data == "START_RECORDING": await sonic.start_audio_stream()
                    elif data == "STOP_RECORDING": await sonic.end_audio_stream()
            except RuntimeError as re:
                print(f"[WS] Runtime Error: {re}")
                break
    except WebSocketDisconnect:
        print(f"[WS] Disconnected: {session_id}")
    except Exception as e:
        print(f"[WS] Generic Error: {e}")
    finally:
        sonic.is_active = False
        # Save chat history for persistence across reconnects
        if sonic.chat_history:
            user_chat_histories[session_id] = list(sonic.chat_history)
            print(f"[WS] Saved {len(sonic.chat_history)} history turns for {session_id}.")
        # Only pop if we are the current session being cleaned up
        if active_sessions.get(session_id) == sonic:
            active_sessions.pop(session_id, None)
            print(f"[WS] Session {session_id} cleaned up.")
        else:
            print(f"[WS] Session {session_id} replaced by newer connection.")
