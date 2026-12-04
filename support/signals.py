from django.db.models.signals import post_save
from django.dispatch import receiver
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Ticket

@receiver(post_save, sender=Ticket)
def send_realtime_notification(sender, instance, created, **kwargs):
    if created:
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "admin_notifications",
            {
                "type": "send_notification",
                "id": instance.id,
                "sender": instance.get_sender_name(),
                "subject": instance.subject,
                "time": instance.created_at.strftime("%d %b %Y, %H:%M")
            }
        )