# job_notifications/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth import get_user_model

User = get_user_model()

class JobConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user_id = self.scope['url_route']['kwargs']['user_id']
        
        # Verify authentication
        if self.scope["user"].is_anonymous or str(self.scope["user"].id) != self.user_id:
            await self.close()
            return
        
        self.group_name = f"user_{self.user_id}"
        
        # Join the group
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )
        
        await self.accept()
    
    async def disconnect(self, close_code):
        # Leave the group
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name
            )
    
    # Receive message from WebSocket (from frontend)
    async def receive(self, text_data):
        # This is optional, can be used for acknowledgments
        data = json.loads(text_data)
        
        # Example response to client
        await self.send(text_data=json.dumps({
            'type': 'acknowledgement',
            'message': 'Message received'
        }))
    
    # Receive message from group (from backend)
    async def job_status(self, event):
        # Send message to WebSocket
        await self.send(text_data=json.dumps(event['message']))