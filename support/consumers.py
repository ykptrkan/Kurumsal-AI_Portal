import json
from channels.generic.websocket import AsyncWebsocketConsumer

class AdminNotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        # Sadece adminler bu bildirim kanalına bağlanabilir
        if self.scope["user"].is_superuser:
            await self.channel_layer.group_add("admin_notifications", self.channel_name)
            await self.accept()
        else:
            await self.close()

    async def disconnect(self, close_code):
        if self.scope["user"].is_superuser:
            await self.channel_layer.group_discard("admin_notifications", self.channel_name)

    async def send_notification(self, event):
        # Sinyalden gelen veriyi Admin'in JS tarafına göndeririz
        await self.send(text_data=json.dumps({
            "id": event["id"],
            "sender": event["sender"],
            "subject": event["subject"],
            "time": event["time"]
        }))