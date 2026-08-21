import json
import logging
from typing import Dict, List, Any, Optional
from websockets.server import WebSocketServerProtocol

logger = logging.getLogger("codecollab.room_manager")

class RoomManager:
    """Manages active rooms, multiple project files, and user connections."""
    
    def __init__(self) -> None:
        # Maps room_id -> dict of username -> WebSocketServerProtocol
        self.rooms: Dict[str, Dict[str, WebSocketServerProtocol]] = {}
        # Maps room_id -> dict of relative_filepath -> code_content
        self.room_files: Dict[str, Dict[str, str]] = {}

    def get_users(self, room_id: str) -> List[str]:
        """Returns the list of active usernames in a room."""
        if room_id in self.rooms:
            return list(self.rooms[room_id].keys())
        return []

    def get_all_files(self, room_id: str) -> Dict[str, str]:
        """Returns all synced files and their contents for a room."""
        return self.room_files.get(room_id, {})

    def get_code(self, room_id: str, filepath: str) -> str:
        """Returns the code content of a specific file in a room."""
        return self.room_files.get(room_id, {}).get(filepath, "")

    def update_code(self, room_id: str, filepath: str, code: str) -> None:
        """Updates the stored code content of a specific file in a room."""
        if room_id not in self.room_files:
            self.room_files[room_id] = {}
        self.room_files[room_id][filepath] = code

    def add_user(self, room_id: str, username: str, websocket: WebSocketServerProtocol) -> bool:
        """Adds a user to a room. Returns True if successful, False if username taken."""
        if room_id not in self.rooms:
            self.rooms[room_id] = {}
            self.room_files[room_id] = {}

        if username in self.rooms[room_id]:
            return False

        self.rooms[room_id][username] = websocket
        return True

    def remove_user(self, room_id: str, username: str) -> None:
        """Removes a user from a room and cleans up empty rooms."""
        if room_id in self.rooms and username in self.rooms[room_id]:
            del self.rooms[room_id][username]
            logger.info(f"Removed user {username} from room {room_id}")
            
            # Clean up room if empty
            if not self.rooms[room_id]:
                del self.rooms[room_id]
                if room_id in self.room_files:
                    del self.room_files[room_id]
                logger.info(f"Cleaned up empty room {room_id}")

    async def broadcast(self, room_id: str, message: Dict[str, Any], exclude_username: Optional[str] = None) -> None:
        """Broadcasts a JSON-serializable message to all clients in a room."""
        if room_id not in self.rooms:
            return

        payload = json.dumps(message)
        clients = self.rooms[room_id]
        
        import asyncio
        send_tasks = []
        for username, ws in clients.items():
            if exclude_username and username == exclude_username:
                continue
            send_tasks.append(self._safe_send(ws, payload, username, room_id))
            
        if send_tasks:
            await asyncio.gather(*send_tasks)

    async def _safe_send(self, ws: WebSocketServerProtocol, payload: str, username: str, room_id: str) -> None:
        try:
            await ws.send(payload)
        except Exception as e:
            logger.error(f"Failed to send broadcast to {username} in room {room_id}: {e}")
