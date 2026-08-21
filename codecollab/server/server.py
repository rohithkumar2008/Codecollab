import asyncio
import json
import logging
import sys
from typing import Dict, Any, Optional
import websockets
from websockets.server import WebSocketServerProtocol, serve

from room_manager import RoomManager
from executor import CodeExecutor

# Configure logging to stdout
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("codecollab.server")

room_manager = RoomManager()
executor = CodeExecutor(timeout=5.0)

async def handle_message(
    websocket: WebSocketServerProtocol,
    username: str,
    room_id: str,
    message_dict: Dict[str, Any]
) -> None:
    """Handles incoming client messages after successful room joining."""
    msg_type = message_dict.get("type")
    
    if msg_type == "initialize-room":
        files = message_dict.get("files", {})
        logger.info(f"Initializing room {room_id} with {len(files)} files from {username}")
        for fp, content in files.items():
            room_manager.update_code(room_id, fp, content)
        # Broadcast initialization to other clients
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "workspace-initialized",
                "files": files
            },
            exclude_username=username
        )
        
    elif msg_type == "code-change":
        filepath = message_dict.get("filepath", "main.py")
        code = message_dict.get("code", "")
        room_manager.update_code(room_id, filepath, code)
        
        # Broadcast code change to other users in the room
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "code-broadcast",
                "username": username,
                "filepath": filepath,
                "code": code
            },
            exclude_username=username
        )
        
    elif msg_type == "chat-message":
        msg_text = message_dict.get("message", "")
        # Broadcast chat message to everyone in the room
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "chat-broadcast",
                "username": username,
                "message": msg_text
            }
        )
        
    elif msg_type == "cursor-change":
        index = message_dict.get("index", "1.0")
        filepath = message_dict.get("filepath", "main.py")
        # Broadcast cursor change to other users in the room
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "cursor-broadcast",
                "username": username,
                "filepath": filepath,
                "index": index
            },
            exclude_username=username
        )
        
    elif msg_type == "run-code":
        filepath = message_dict.get("filepath", "main.py")
        code = room_manager.get_code(room_id, filepath)
        
        # Broadcast that execution is starting
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "run-status",
                "status": "running",
                "filepath": filepath,
                "username": username
            }
        )
        
        # Execute code
        result = await executor.execute_python(code)
        
        # Broadcast execution results to everyone in the room
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "run-status",
                "status": result["status"],
                "output": result["output"],
                "filepath": filepath,
                "username": username
            }
        )
    else:
        logger.warning(f"Unknown message type: {msg_type} from {username}")

async def client_handler(websocket: WebSocketServerProtocol) -> None:
    """Handles connection lifecycle for a single WebSocket client."""
    peer = websocket.remote_address
    logger.info(f"New connection from {peer}")
    
    username: Optional[str] = None
    room_id: Optional[str] = None
    
    try:
        # First message must be a 'join' event
        first_message = await websocket.recv()
        try:
            join_data = json.loads(first_message)
        except json.JSONDecodeError:
            logger.warning(f"Invalid JSON received from {peer} during handshake")
            await websocket.close(1003, "Invalid JSON")
            return
            
        if not isinstance(join_data, dict) or join_data.get("type") != "join":
            logger.warning(f"First message from {peer} was not 'join'")
            await websocket.close(1003, "First message must be a join event")
            return
            
        username = join_data.get("username")
        room_id = join_data.get("room_id")
        
        if not username or not room_id:
            logger.warning(f"Invalid join parameters from {peer}")
            await websocket.close(1003, "Missing username or room_id")
            return
            
        # Try to register user
        success = room_manager.add_user(room_id, username, websocket)
        if not success:
            logger.warning(f"Username '{username}' already taken in room '{room_id}'")
            # Close with custom status code indicating username taken
            await websocket.close(3001, "Username already taken")
            return
            
        logger.info(f"User '{username}' successfully joined room '{room_id}'")
        
        # Send join-success event to the joining client
        current_users = room_manager.get_users(room_id)
        current_files = room_manager.get_all_files(room_id)
        await websocket.send(json.dumps({
            "type": "join-success",
            "users": current_users,
            "files": current_files
        }))
        
        # Broadcast user-joined event to all users in the room
        await room_manager.broadcast(
            room_id=room_id,
            message={
                "type": "user-joined",
                "username": username,
                "users": current_users
            }
        )
        
        # Listen for messages from client
        async for raw_msg in websocket:
            try:
                msg_dict = json.loads(raw_msg)
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON received from {username} in room {room_id}")
                continue
                
            await handle_message(websocket, username, room_id, msg_dict)
            
    except websockets.exceptions.ConnectionClosedOK:
        logger.info(f"Connection cleanly closed for {username or peer}")
    except websockets.exceptions.ConnectionClosedError as e:
        logger.warning(f"Connection closed with error for {username or peer}: {e}")
    except Exception as e:
        logger.error(f"Error handling connection for {username or peer}: {e}", exc_info=True)
    finally:
        # Cleanup connection
        if room_id and username:
            room_manager.remove_user(room_id, username)
            # Broadcast user-left event
            current_users = room_manager.get_users(room_id)
            await room_manager.broadcast(
                room_id=room_id,
                message={
                    "type": "user-left",
                    "username": username,
                    "users": current_users
                }
            )

async def main() -> None:
    host = "localhost"
    port = 8765
    logger.info(f"Starting WebSocket server on ws://{host}:{port}...")
    async with serve(client_handler, host, port):
        await asyncio.Future()  # run forever

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server shut down by user.")
