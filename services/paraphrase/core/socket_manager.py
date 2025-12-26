"""Socket.IO Manager for real-time paraphrase streaming."""
import json
from typing import Optional
import socketio

from utils.logger import get_logger

logger = get_logger(__name__)


class SocketManager:
    """Manages Socket.IO connections and event emissions."""
    
    def __init__(self):
        self.sio = socketio.AsyncServer(
            async_mode='asgi',
            cors_allowed_origins='*',
            logger=False,
            engineio_logger=False,
        )
        self._setup_handlers()
    
    def _setup_handlers(self):
        """Setup Socket.IO event handlers."""
        
        @self.sio.event
        async def connect(sid, environ, auth):
            """Handle client connection."""
            token = auth.get('token') if auth else None
            logger.info(
                "socket_connected",
                sid=sid,
                has_token=bool(token),
            )
            return True
        
        @self.sio.event
        async def disconnect(sid):
            """Handle client disconnection."""
            logger.info("socket_disconnected", sid=sid)
    
    async def emit_plain(
        self,
        sid: str,
        data: str,
        event_id: Optional[str] = None,
    ):
        """Emit plain text chunk during paraphrasing.
        
        Args:
            sid: Socket session ID to emit to
            data: Text chunk or ':end:' to signal completion
            event_id: Optional event ID for tracking
        """
        try:
            await self.sio.emit('paraphrase-plain', data, to=sid)
            if data != ':end:':
                logger.debug(
                    "socket_emit_plain",
                    sid=sid,
                    chunk_length=len(data),
                )
        except Exception as e:
            logger.error(
                "socket_emit_error",
                socket_event="paraphrase-plain",
                sid=sid,
                error=str(e),
            )
    
    async def emit_tagging(
        self,
        sid: str,
        index: int,
        data: list,
        event_id: str,
    ):
        """Emit tagging data for a sentence.
        
        Args:
            sid: Socket session ID to emit to
            index: Sentence index (0-based)
            data: List of word objects with type info
            event_id: Event ID for matching on frontend
        """
        try:
            payload = json.dumps({
                'index': index,
                'eventId': event_id,
                'data': data,
            })
            await self.sio.emit('paraphrase-tagging', payload, to=sid)
            logger.debug(
                "socket_emit_tagging",
                sid=sid,
                index=index,
                words_count=len(data),
            )
        except Exception as e:
            logger.error(
                "socket_emit_error",
                socket_event="paraphrase-tagging",
                sid=sid,
                error=str(e),
            )
    
    async def emit_synonyms(
        self,
        sid: str,
        index: int,
        data: list,
        event_id: str,
    ):
        """Emit synonym data for a sentence.
        
        Args:
            sid: Socket session ID to emit to
            index: Sentence index (0-based)
            data: List of word objects with synonyms
            event_id: Event ID for matching on frontend
        """
        try:
            payload = json.dumps({
                'index': index,
                'eventId': event_id,
                'data': data,
            })
            await self.sio.emit('paraphrase-synonyms', payload, to=sid)
            logger.debug(
                "socket_emit_synonyms",
                sid=sid,
                index=index,
            )
        except Exception as e:
            logger.error(
                "socket_emit_error",
                socket_event="paraphrase-synonyms",
                sid=sid,
                error=str(e),
            )
    
    async def emit_end(self, sid: str, event_type: str):
        """Emit end signal for an event stream.
        
        Args:
            sid: Socket session ID
            event_type: 'plain', 'tagging', or 'synonyms'
        """
        event_name = f'paraphrase-{event_type}'
        try:
            await self.sio.emit(event_name, ':end:', to=sid)
            logger.debug(
                "socket_emit_end",
                sid=sid,
                socket_event=event_name,
            )
        except Exception as e:
            logger.error(
                "socket_emit_end_error",
                socket_event=event_name,
                sid=sid,
                error=str(e),
            )
    
    async def emit_error(self, sid: str, error: str, event_id: Optional[str] = None):
        """Emit error event to client.
        
        Args:
            sid: Socket session ID
            error: Error message
            event_id: Optional event ID for tracking
        """
        try:
            payload = json.dumps({
                'error': error,
                'eventId': event_id,
            })
            await self.sio.emit('paraphrase-error', payload, to=sid)
            logger.error(
                "socket_emit_client_error",
                sid=sid,
                error=error,
            )
        except Exception as e:
            logger.error(
                "socket_emit_error",
                socket_event="paraphrase-error",
                sid=sid,
                error=str(e),
            )


socket_manager = SocketManager()
