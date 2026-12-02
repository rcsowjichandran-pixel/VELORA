from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .models import ChatConversation


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.conversation_id = self.scope['url_route']['kwargs']['conversation_id']
        if not await self.conversation_exists():
            await self.close(code=4404)
            return
        self.group_name = f'chat_{self.conversation_id.hex}'
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, 'group_name'):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def chat_message(self, event):
        await self.send_json(event['message'])

    async def receive_json(self, content, **kwargs):
        await self.close(code=1008)

    @database_sync_to_async
    def conversation_exists(self):
        return ChatConversation.objects.filter(pk=self.conversation_id, is_open=True).exists()
