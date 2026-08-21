import asyncio
import logging
import os
import sys
import tempfile
from typing import Dict, Any

logger = logging.getLogger("codecollab.executor")

class CodeExecutor:
    """Asynchronously executes code in a temporary subprocess with resource limits (timeout)."""
    
    def __init__(self, timeout: float = 5.0) -> None:
        self.timeout: float = timeout

    async def execute_python(self, code: str) -> Dict[str, Any]:
        """Runs python code block, returning a dict with execution status and output."""
        # Create a unique temporary file to run the python script
        temp_dir = tempfile.gettempdir()
        temp_path = os.path.join(temp_dir, f"codecollab_exec_{os.getpid()}.py")
        
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                f.write(code)
            
            logger.info(f"Initiating code execution for temp file {temp_path}...")
            
            # Start process asynchronously using current python interpreter
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                temp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                # Wait for execution to finish or hit timeout limit
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=self.timeout
                )
                stdout_str = stdout.decode("utf-8", errors="replace")
                stderr_str = stderr.decode("utf-8", errors="replace")
                
                # Combine stdout and stderr for console output
                combined = stdout_str
                if stderr_str:
                    if combined:
                        combined += "\n"
                    combined += stderr_str
                    
                status = "success" if proc.returncode == 0 else "error"
                return {
                    "status": status,
                    "output": combined if combined else "[Execution finished with no output]"
                }
                
            except asyncio.TimeoutError:
                logger.warning(f"Execution timed out after {self.timeout} seconds. Killing process...")
                try:
                    proc.kill()
                    await proc.wait()
                except ProcessLookupError:
                    pass
                return {
                    "status": "timeout",
                    "output": f"Execution Error: Time limit of {self.timeout}s exceeded."
                }
                
        except Exception as e:
            logger.exception("Error executing code")
            return {
                "status": "error",
                "output": f"Failed to initiate execution: {e}"
            }
        finally:
            # Clean up the temporary execution file
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception as e:
                    logger.warning(f"Failed to remove temp file {temp_path}: {e}")
