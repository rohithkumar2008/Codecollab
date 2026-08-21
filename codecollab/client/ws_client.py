import asyncio
import json
import logging
import threading
from typing import Dict, Any, Callable, Optional
import websockets
from websockets.client import WebSocketClientProtocol

logger = logging.getLogger("codecollab.ws_client")

class WebSocketClient:
    """Manages thread-safe communication with the CodeCollab server."""
    
    def __init__(
        self,
        url: str,
        on_message: Callable[[Dict[str, Any]], None],
        on_status: Callable[[str], None]
    ) -> None:
        self.url: str = url
        self.on_message: Callable[[Dict[str, Any]], None] = on_message
        self.on_status: Callable[[str], None] = on_status
        
        self.websocket: Optional[WebSocketClientProtocol] = None
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.thread: Optional[threading.Thread] = None
        self.username: str = ""
        self.room_id: str = ""
        self.running: bool = False

    def connect(self, username: str, room_id: str) -> None:
        """Starts the connection thread."""
        if self.running:
            return
        self.username = username
        self.room_id = room_id
        self.running = True
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()

    def _run_loop(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._connect_and_listen())
        except Exception as e:
            logger.error(f"Uncaught event loop exception: {e}")
        finally:
            self.loop.close()
            self.loop = None

    async def _connect_and_listen(self) -> None:
        self.on_status("Connecting...")
        try:
            async with websockets.connect(self.url) as ws:
                self.websocket = ws
                
                # Send join message
                join_msg = {
                    "type": "join",
                    "username": self.username,
                    "room_id": self.room_id
                }
                await ws.send(json.dumps(join_msg))
                
                # Listen loop
                async for raw_msg in ws:
                    try:
                        data = json.loads(raw_msg)
                        self.on_message(data)
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON received: {raw_msg}")
                        
        except websockets.exceptions.ConnectionClosed as e:
            if e.code == 3001:
                self.on_status("Error: Username already taken.")
            else:
                reason = e.reason if e.reason else f"Code {e.code}"
                self.on_status(f"Disconnected: {reason}")
        except ConnectionError as e:
            logger.error(f"Connection failed: {e}")
            self.on_status(f"Connection failed: Server is not running or unreachable.")
        except Exception as e:
            logger.exception("Connection error")
            self.on_status(f"Connection failed: {e}")
        finally:
            self.websocket = None
            self.running = False

    def send(self, message: Dict[str, Any]) -> None:
        """Sends a message to the server. Thread-safe."""
        if self.websocket and self.loop and self.running:
            payload = json.dumps(message)
            asyncio.run_coroutine_threadsafe(self.websocket.send(payload), self.loop)

    def disconnect(self) -> None:
        """Disconnects cleanly from the server."""
        self.running = False
        if self.websocket and self.loop:
            asyncio.run_coroutine_threadsafe(self.websocket.close(), self.loop)
